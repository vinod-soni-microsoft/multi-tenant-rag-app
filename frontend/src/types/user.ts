/** Minimal user info decoded from token or returned by auth. */

export interface User {
  userId: string;
  displayName: string;
  email: string;
}