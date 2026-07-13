import api from "@/api/client";

export interface MeResponse {
  id: number;
  username: string;
  display_name: string;
  kind: string;
  is_superuser: boolean;
  role_names: string[];
}

/** Login either succeeds with the user, or asks for the TOTP second factor. */
export type LoginResponse = MeResponse | { totp_required: true };

export function isTotpChallenge(d: LoginResponse): d is { totp_required: true } {
  return (d as { totp_required?: boolean }).totp_required === true;
}

export interface TrustedDevice {
  id: number;
  label: string;
  last_seen_at: string | null;
  expires_at: string;
  expired: boolean;
  current: boolean;
}

/** Real session-based auth endpoints (httpOnly cookie + CSRF). */
export const authApi = {
  me: () => api.get<MeResponse>("/auth/me/"),
  login: (
    username: string,
    secret: string,
    opts?: { otp?: string; rememberDevice?: boolean },
  ) =>
    api.post<LoginResponse>("/auth/login/", {
      username,
      secret,
      otp: opts?.otp,
      remember_device: opts?.rememberDevice ?? false,
    }),
  logout: () => api.post("/auth/logout/"),
  devices: () => api.get<TrustedDevice[]>("/auth/devices/"),
  revokeDevice: (id: number) => api.delete(`/auth/devices/${id}/`),
};
