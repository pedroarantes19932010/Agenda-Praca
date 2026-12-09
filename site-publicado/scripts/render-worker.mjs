export function renderWorker(runtime, assets, seed) {
  const replacements = {
    __ASSETS__: JSON.stringify(assets),
    __SEED__: JSON.stringify(seed),
  };
  const seen = new Set();
  const result = runtime.replace(/\b(__ASSETS__|__SEED__)\b/g, (marker) => {
    if (seen.has(marker)) throw new Error("Duplicate Worker placeholder: " + marker);
    seen.add(marker);
    return replacements[marker];
  });
  for (const marker of Object.keys(replacements)) {
    if (!seen.has(marker)) throw new Error("Missing Worker placeholder: " + marker);
  }
  return result;
}
