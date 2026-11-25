import { readFile, writeFile, copyFile } from 'node:fs/promises';
import { resolve } from 'node:path';

export async function buildSharedMap(root) {
  const source = resolve(root, 'src/features/shared-map'), dist = resolve(root, 'dist');
  for (const name of ['shared-map.js', 'map-controls.js', 'shared-map-preview.js', 'shared-map.css', 'shared-map-preview.html']) {
    const text = (await readFile(resolve(source, name), 'utf8'))
      .replaceAll('../map/road-map.js', './road-map.js').replaceAll('../hazards/hazard-map.js', './hazard-map.js');
    await writeFile(resolve(dist, name), text);
  }
  await copyFile(resolve(source, 'coverage.json'), resolve(dist, 'shared-map-coverage.json'));
  const enabled = process.env.VITE_MAP_BASEMAP_ENABLED !== 'false';
  const styleUrl = process.env.VITE_MAP_STYLE_URL?.trim();
  const tileUrl = process.env.VITE_MAP_TILE_URL?.trim();
  const attribution = process.env.VITE_MAP_ATTRIBUTION?.trim();
  if ((styleUrl || tileUrl) && !attribution) throw new Error('Custom basemap requires VITE_MAP_ATTRIBUTION');
  await writeFile(resolve(dist, 'shared-map-config.json'), JSON.stringify({
    apiUrl: process.env.VITE_API_URL ?? '/api/v1',
    basemap: {enabled, ...(styleUrl ? {styleUrl} : {}), ...(tileUrl ? {tiles: [tileUrl]} : {}), ...(attribution ? {attribution} : {})},
  }, null, 2));
}
