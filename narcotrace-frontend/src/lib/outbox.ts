import { openDB, type DBSchema, type IDBPDatabase } from 'idb'
import type { EvidenceRecord, HashedCustodyEvent, KitInfo, SyncStatus } from '@/types'
import { registerOutboxBackgroundSync } from '@/lib/background-sync'

export interface OutboxItem {
  id: string
  record: EvidenceRecord
  imageBlob: Blob
  custodyChain: HashedCustodyEvent[]
  syncState: SyncStatus
  attempts: number
  lastError: string | null
  createdAt: string
  updatedAt: string
  syncedAt: string | null
  nextAttemptAt: number
}

export interface EncryptedOutboxImage {
  version: 1
  iv: Uint8Array
  ciphertext: Uint8Array
  mediaType: string
}

type StoredOutboxItem = Omit<OutboxItem, 'imageBlob'> & {
  imageBlob?: Blob
  encryptedImage?: EncryptedOutboxImage
}

interface EvidenceDatabase extends DBSchema {
  outbox: {
    key: string
    value: StoredOutboxItem
    indexes: { 'by-sync-state': SyncStatus }
  }
  kits: { key: string; value: KitInfo }
  cryptoKeys: { key: string; value: { id: string; key: CryptoKey } }
}

let database: Promise<IDBPDatabase<EvidenceDatabase>> | null = null

export function supportsOfflinePhotoEncryption(): boolean {
  return typeof crypto !== 'undefined'
    && typeof crypto.subtle?.encrypt === 'function'
    && typeof indexedDB !== 'undefined'
}

function db(): Promise<IDBPDatabase<EvidenceDatabase>> {
  if (!database) {
    database = openDB<EvidenceDatabase>('vigil-evidence', 2, {
      upgrade(upgradeDb, oldVersion) {
        if (!upgradeDb.objectStoreNames.contains('outbox')) {
          const outbox = upgradeDb.createObjectStore('outbox', { keyPath: 'id' })
          outbox.createIndex('by-sync-state', 'syncState')
        }
        if (!upgradeDb.objectStoreNames.contains('kits')) {
          upgradeDb.createObjectStore('kits', { keyPath: 'id' })
        }
        if (!upgradeDb.objectStoreNames.contains('cryptoKeys')) {
          upgradeDb.createObjectStore('cryptoKeys', { keyPath: 'id' })
        }
        void oldVersion
      },
    })
  }
  return database
}

async function outboxCryptoKey(): Promise<CryptoKey> {
  const database = await db()
  const existing = await database.get('cryptoKeys', 'outbox-image-key')
  if (existing?.key) return existing.key
  const key = await crypto.subtle.generateKey(
    { name: 'AES-GCM', length: 256 },
    false,
    ['encrypt', 'decrypt'],
  )
  await database.put('cryptoKeys', { id: 'outbox-image-key', key })
  return key
}

async function encryptOutboxImage(imageBlob: Blob): Promise<EncryptedOutboxImage> {
  const iv = crypto.getRandomValues(new Uint8Array(12))
  const plaintext = new Uint8Array(await imageBlob.arrayBuffer())
  const ivBuffer = iv.slice().buffer
  const plaintextBuffer = plaintext.slice().buffer
  const ciphertext = new Uint8Array(await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv: ivBuffer },
    await outboxCryptoKey(),
    plaintextBuffer,
  ))
  return { version: 1, iv, ciphertext, mediaType: imageBlob.type || 'image/jpeg' }
}

async function decryptOutboxImage(encrypted: EncryptedOutboxImage): Promise<Blob> {
  const ivBuffer = encrypted.iv.slice().buffer
  const ciphertextBuffer = encrypted.ciphertext.slice().buffer
  const plaintext = await crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: ivBuffer },
    await outboxCryptoKey(),
    ciphertextBuffer,
  )
  return new Blob([plaintext], { type: encrypted.mediaType || 'image/jpeg' })
}

async function decryptOutboxItem(stored: StoredOutboxItem): Promise<OutboxItem> {
  if (stored.encryptedImage) {
    return {
      ...stored,
      imageBlob: await decryptOutboxImage(stored.encryptedImage),
    } as OutboxItem
  }
  if (!stored.imageBlob) throw new Error('Outbox item has no image payload')
  return { ...stored, imageBlob: stored.imageBlob } as OutboxItem
}

export async function getOutbox(): Promise<OutboxItem[]> {
  const stored = await (await db()).getAll('outbox')
  const items = await Promise.all(stored.map((item) => decryptOutboxItem(item)))
  await Promise.all(items.map((item, index) =>
    stored[index].encryptedImage ? Promise.resolve() : putOutbox(item),
  ))
  return items
}

export async function getOutboxItem(id: string): Promise<OutboxItem | undefined> {
  const stored = await (await db()).get('outbox', id)
  if (!stored) return undefined
  const item = await decryptOutboxItem(stored)
  if (!stored.encryptedImage) await putOutbox(item)
  return item
}

export async function putOutbox(item: OutboxItem): Promise<void> {
  const encryptedImage = await encryptOutboxImage(item.imageBlob)
  const { imageBlob, ...rest } = item
  void imageBlob
  await (await db()).put('outbox', { ...rest, encryptedImage })
  window.dispatchEvent(new Event('vigil:outbox-updated'))
  void registerOutboxBackgroundSync().catch((error: unknown) => {
    console.warn('Unable to register background evidence sync.', error)
  })
}

export async function removeOutbox(id: string): Promise<void> {
  await (await db()).delete('outbox', id)
  window.dispatchEvent(new Event('vigil:outbox-updated'))
}

export async function saveKits(kits: KitInfo[]): Promise<void> {
  const database = await db()
  const tx = database.transaction('kits', 'readwrite')
  await Promise.all([...kits.map((kit) => tx.store.put(kit)), tx.done])
}

export async function getCachedKits(): Promise<KitInfo[]> {
  return (await db()).getAll('kits')
}

export function retryDelayMs(attempts: number): number {
  return Math.min(5 * 60_000, 1_000 * (2 ** Math.max(0, attempts - 1)))
}

export function syncStatusAfterError(status: number): 'retry' | 'failed' {
  return status === 0 || status === 401 || status === 408 || status === 429 || status >= 500 ? 'retry' : 'failed'
}

export function beginOutboxSync(item: OutboxItem, at = new Date().toISOString()): OutboxItem {
  if (item.syncState !== 'pending') throw new Error(`Cannot start sync from ${item.syncState}`)
  return {
    ...item,
    syncState: 'uploading',
    record: { ...item.record, syncStatus: 'uploading' },
    attempts: item.attempts + 1,
    updatedAt: at,
  }
}

export function completeOutboxSync(item: OutboxItem, at = new Date().toISOString()): OutboxItem {
  if (item.syncState !== 'uploading') throw new Error(`Cannot complete sync from ${item.syncState}`)
  return {
    ...item,
    syncState: 'synced',
    record: { ...item.record, syncStatus: 'synced' },
    lastError: null,
    syncedAt: at,
    updatedAt: at,
    nextAttemptAt: 0,
  }
}

export function failOutboxSync(item: OutboxItem, status: number, errorCode: string, now = Date.now()): OutboxItem {
  if (item.syncState !== 'uploading') throw new Error(`Cannot fail sync from ${item.syncState}`)
  const disposition = syncStatusAfterError(status)
  return {
    ...item,
    syncState: disposition === 'failed' ? 'failed' : 'pending',
    record: {
      ...item.record,
      syncStatus: disposition === 'failed' ? 'failed' : 'pending',
      analysisStatus: disposition === 'failed' && item.record.analysisStatus === 'awaiting_analysis'
        ? 'failed'
        : item.record.analysisStatus,
    },
    lastError: errorCode,
    updatedAt: new Date(now).toISOString(),
    nextAttemptAt: disposition === 'failed' ? 0 : now + retryDelayMs(item.attempts),
  }
}
