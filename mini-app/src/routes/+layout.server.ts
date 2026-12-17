import { backend } from '$lib/server/backend';
import type { Catalog } from '$lib/types';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = async ({ depends }) => {
  depends('nori:catalog');
  try {
    const response = await backend('/api/catalog', { signal: AbortSignal.timeout(4000) });
    if (response.ok) return { catalog: await response.json() as Catalog };
  } catch {
    // The layout can still render and let the visitor retry.
  }
  return { catalog: null };
};
