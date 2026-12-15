/** Keep display names unique across locally editable and recovered experiments. */
export const MAX_EXPERIMENT_NAME = 120;

export function nameTaken(experiments, name, except) {
  const key = name.trim().toLowerCase();
  return experiments.some((entry) => entry.id !== except && entry.name.toLowerCase() === key);
}

/** Reserve space for the suffix even when the source name is already at its limit. */
export function duplicateName(experiments, source) {
  let count = 1;
  while (true) {
    const suffix = count === 1 ? ' (Copy)' : ` (Copy ${count})`;
    const name = source.slice(0, MAX_EXPERIMENT_NAME - suffix.length) + suffix;
    if (!nameTaken(experiments, name)) return name;
    count += 1;
  }
}
