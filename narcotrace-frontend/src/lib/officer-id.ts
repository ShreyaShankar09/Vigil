const OFFICER_ID_PATTERN = /^[A-Za-z0-9]{8}$/

export function isValidOfficerId(value: string): boolean {
  return value.length === 8 && OFFICER_ID_PATTERN.test(value)
}
