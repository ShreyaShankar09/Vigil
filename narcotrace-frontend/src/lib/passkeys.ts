import {
  apiPasskeyAuthenticationOptions,
  apiPasskeyAuthenticationVerify,
  apiPasskeyRegistrationOptions,
  apiPasskeyRegistrationVerify,
  type AuthUser,
  type PasskeyOptions,
} from '@/lib/api'

function decodeBase64Url(value: string): ArrayBuffer {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/')
  const padded = base64.padEnd(Math.ceil(base64.length / 4) * 4, '=')
  const binary = atob(padded)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index)
  }
  return bytes.buffer
}

function encodeBase64Url(value: ArrayBuffer): string {
  const bytes = new Uint8Array(value)
  let binary = ''
  for (const byte of bytes) binary += String.fromCharCode(byte)
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function publicKeyCredential(options: PasskeyOptions): PublicKeyCredentialCreationOptions {
  if (!options.rp || !options.user || !options.pubKeyCredParams) {
    throw new Error('Invalid passkey registration options')
  }
  return {
    challenge: decodeBase64Url(options.challenge),
    rp: options.rp,
    user: { ...options.user, id: decodeBase64Url(options.user.id) },
    pubKeyCredParams: options.pubKeyCredParams,
    timeout: options.timeout,
    authenticatorSelection: {
      authenticatorAttachment: 'platform',
      residentKey: 'preferred',
      userVerification: 'required',
    },
    excludeCredentials: options.excludeCredentials?.map(({ id, type }) => ({
      id: decodeBase64Url(id),
      type,
    })),
  }
}

function publicKeyRequestOptions(options: PasskeyOptions): PublicKeyCredentialRequestOptions {
  if (!options.rpId) throw new Error('Invalid passkey authentication options')
  return {
    challenge: decodeBase64Url(options.challenge),
    rpId: options.rpId,
    timeout: options.timeout,
    userVerification: 'required',
    allowCredentials: options.allowCredentials?.map(({ id, type }) => ({
      id: decodeBase64Url(id),
      type,
    })),
  }
}

function serializeAttestation(credential: PublicKeyCredential): Record<string, unknown> {
  const response = credential.response as AuthenticatorAttestationResponse
  const serialized: Record<string, unknown> = {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      attestationObject: encodeBase64Url(response.attestationObject),
    },
  }
  if (typeof response.getTransports === 'function') {
    const responseData = serialized.response as Record<string, unknown>
    responseData.transports = response.getTransports()
  }
  return serialized
}

function serializeAssertion(credential: PublicKeyCredential): Record<string, unknown> {
  const response = credential.response as AuthenticatorAssertionResponse
  return {
    id: credential.id,
    rawId: encodeBase64Url(credential.rawId),
    type: credential.type,
    response: {
      clientDataJSON: encodeBase64Url(response.clientDataJSON),
      authenticatorData: encodeBase64Url(response.authenticatorData),
      signature: encodeBase64Url(response.signature),
      userHandle: response.userHandle ? encodeBase64Url(response.userHandle) : null,
    },
  }
}

export function supportsPasskeys(): boolean {
  return typeof window !== 'undefined'
    && window.isSecureContext
    && typeof window.PublicKeyCredential !== 'undefined'
    && typeof navigator.credentials?.create === 'function'
    && typeof navigator.credentials?.get === 'function'
}

export async function registerPasskey(): Promise<void> {
  if (!supportsPasskeys()) throw new Error('Passkeys require a secure, supported browser')
  const options = await apiPasskeyRegistrationOptions()
  const credential = await navigator.credentials.create({ publicKey: publicKeyCredential(options) })
  if (!(credential instanceof PublicKeyCredential)) throw new Error('Passkey registration was cancelled')
  await apiPasskeyRegistrationVerify(options.challenge_id, serializeAttestation(credential))
}

export async function authenticateWithPasskey(officerId: string): Promise<AuthUser> {
  if (!supportsPasskeys()) throw new Error('Passkeys require a secure, supported browser')
  const options = await apiPasskeyAuthenticationOptions(officerId)
  const credential = await navigator.credentials.get({ publicKey: publicKeyRequestOptions(options) })
  if (!(credential instanceof PublicKeyCredential)) throw new Error('Passkey authentication was cancelled')
  return apiPasskeyAuthenticationVerify(options.challenge_id, serializeAssertion(credential))
}
