import { validateSnakeRiver, type SnakeRiverNetwork } from "./snakeRiver";

/**
 * Loaded by plain relative path (not a hashed bundle asset) so the file stays
 * editable after a build: change dist/data/usgs-snake-river-network-v1.json
 * and reload.
 */
export const SNAKE_RIVER_PATH = "data/usgs-snake-river-network-v1.json";

export async function loadSnakeRiver(
  signal?: AbortSignal,
): Promise<SnakeRiverNetwork> {
  const request: RequestInit = { cache: "no-store" };
  if (signal) request.signal = signal;
  const response = await fetch(
    new URL(SNAKE_RIVER_PATH, document.baseURI),
    request,
  );
  if (!response.ok)
    throw new Error(`Snake River request failed with ${response.status}`);
  return validateSnakeRiver(await response.json());
}
