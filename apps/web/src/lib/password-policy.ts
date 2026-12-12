/**
 * Must stay in sync with the backend `PASSWORD_MIN_LENGTH` default. The API
 * remains authoritative and returns `weak_password` if the policy is stricter.
 */
export const MIN_PASSWORD_LENGTH = 12;
