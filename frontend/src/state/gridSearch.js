// Grid drafts retain the editing method. Only effective scalar values cross the API boundary.
const rangeFields = ['start', 'stop', 'step'];
export const isNumericParameter = (parameter) => ['integer', 'number'].includes(parameter.type);

/** Validate a numerical value against the same published bounds used for fixed values. */
export function numericGridIssue(parameter, value) {
  if (!Number.isFinite(value)) return 'Enter a finite number.';
  if (parameter.type === 'integer' && !Number.isSafeInteger(value)) return 'Enter a safe whole number.';
  if (parameter.minimum != null && value < parameter.minimum) return `Use values of at least ${parameter.minimum}.`;
  if (parameter.maximum != null && value > parameter.maximum) return `Use values of at most ${parameter.maximum}.`;
  return null;
}

/** Convert bounded decimal text (including scientific notation) into digits and a power of ten. */
function decimal(text) {
  const input = String(text).trim();
  if (input.length > 64 || !Number.isFinite(Number(input))) return null;
  const match = input.match(/^([+-]?)(\d*)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);
  if (!match || !(match[2] || match[3])) return null;
  const [, sign, whole, fraction = '', exponent = '0'] = match;
  const power = Number(exponent) - fraction.length;
  if (Math.abs(power) > 400) return null;
  const digits = BigInt(sign + whole + fraction);
  return digits !== 0n && Number(input) === 0 ? null : { digits, power };
}

/** Generate a half-open progression using exact decimal comparisons and preflight its size. */
export function generateGridRange(parameter, draft, limit) {
  const invalid = (error) => ({ values: [], error });
  if (!isNumericParameter(parameter)) return invalid('This parameter requires manual values.');
  const decimals = rangeFields.map((key) => decimal(draft[key]));
  if (decimals.some((value) => !value)) return invalid('Enter finite start, stop and step values.');
  if (parameter.type === 'integer' && rangeFields.some((key) => !Number.isSafeInteger(Number(draft[key])))) {
    return invalid('Enter safe whole numbers for start, stop and step.');
  }
  // Align decimal places before comparing the exclusive stop. Binary floating-point
  // addition would otherwise include some endpoints or create artifacts such as 0.30000000000000004.
  const power = Math.min(...decimals.map((item) => item.power));
  const [start, stop, step] = decimals.map((item) => item.digits * 10n ** BigInt(item.power - power));
  if (parameter.type === 'integer' && power < 0
    && [start, stop, step].some((value) => value % (10n ** BigInt(-power)) !== 0n)) {
    return invalid('Enter whole numbers for start, stop and step.');
  }
  if (step === 0n || Number(draft.step) === 0) return invalid('Step must be nonzero.');
  const distance = stop - start;
  if (distance === 0n || (distance > 0n) !== (step > 0n)) return invalid('Set a step that moves from start toward stop.');
  const count = (distance / step) + (distance % step === 0n ? 0n : 1n);
  if (!Number.isSafeInteger(limit) || limit < 1 || count > BigInt(limit)) {
    return invalid(`This range exceeds the limit of ${limit} numerical values. Increase the step or shorten the range.`);
  }
  const values = Array.from({ length: Number(count) }, (_, index) => Number(`${start + BigInt(index) * step}e${power}`));
  if (new Set(values).size !== values.length
    || values.some((value) => step > 0n ? value >= Number(draft.stop) : value <= Number(draft.stop))) {
    return invalid('Use values that stay distinguishable from each other and the stop at browser precision.');
  }
  const issue = values.map((value) => numericGridIssue(parameter, value)).find(Boolean);
  return issue ? invalid(issue) : { values, error: null };
}

/** Count the Cartesian product for one model and one preprocessing option. */
export function modelGridCombinations(search) {
  const lists = Object.values(search ?? {});
  return lists.length ? lists.reduce((product, values) => product * values.length, 1) : 0;
}

/** Identify incomplete enabled searches which cannot be represented by the server schema. */
export function incompleteSearches(model) {
  return Object.entries(model.search_editor ?? {})
    .filter(([id, draft]) => draft.enabled && !model.search_space?.[id]?.length)
    .map(([id]) => id);
}
