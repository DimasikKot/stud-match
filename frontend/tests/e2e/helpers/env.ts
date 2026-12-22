import fs from "node:fs";
import path from "node:path";

export const BACKEND_URL =
  process.env.E2E_BACKEND_URL ?? "https://stud-match.mooo.com/backend/api/v1";

function readDotEnv(): Record<string, string> {
  const envPath = path.resolve(process.cwd(), "..", ".env");
  if (!fs.existsSync(envPath)) {
    return {};
  }

  const result: Record<string, string> = {};
  for (const line of fs.readFileSync(envPath, "utf8").split(/\r?\n/)) {
    const match = line.match(
      /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^#\r\n]*))/,
    );
    if (match) {
      result[match[1]] = (match[2] ?? match[3] ?? match[4] ?? "").trim();
    }
  }
  return result;
}

export interface Credentials {
  email: string;
  password: string;
}

export function adminCredentials(): Credentials {
  const env = readDotEnv();
  const email = process.env.E2E_ADMIN_EMAIL ?? env.ADMIN_EMAIL;
  const password = process.env.E2E_ADMIN_PASSWORD ?? env.ADMIN_PASSWORD;

  if (!email || !password) {
    throw new Error(
      "Не заданы креды администратора: укажи E2E_ADMIN_EMAIL и E2E_ADMIN_PASSWORD " +
        "или ADMIN_EMAIL и ADMIN_PASSWORD в корневом .env",
    );
  }

  return { email, password };
}
