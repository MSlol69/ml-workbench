import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, expect, test } from 'vitest';

import MultiColumnSelector from '../../components/MultiColumnSelector';
import CandidateEditor from './CandidateEditor';
import { generateGridRange } from '../../state/gridSearch';

afterEach(cleanup);

test('F-040 searches exact names and keeps bulk selection independent of the filter', () => {
  function Picker() {
    const [values, setValues] = useState([]);
    return <MultiColumnSelector names={['Alpha', 'BETA_long_exact_name', 'Gamma']}
      values={values} limit={3} onChange={setValues} />;
  }
  render(<Picker />);
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'beta' } });
  expect(screen.getAllByRole('checkbox')).toHaveLength(1);
  fireEvent.click(screen.getByRole('button', { name: 'Select all eligible' }));
  expect(screen.getByText('3 of 3 selected')).toBeTruthy();
  expect(screen.getByRole('checkbox', { name: 'BETA_long_exact_name' }).checked).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: 'Clear selection' }));
  expect(screen.getByText('0 of 3 selected')).toBeTruthy();
});

test('F-040 disables additions at the analysis limit and leaves selected rows removable', () => {
  render(<MultiColumnSelector names={['A', 'B']} values={['A']} limit={1} onChange={() => {}} />);
  expect(screen.getByRole('button', { name: 'Select all eligible' }).disabled).toBe(true);
  expect(screen.getByRole('checkbox', { name: 'A' }).disabled).toBe(false);
  expect(screen.getByRole('checkbox', { name: 'B' }).disabled).toBe(true);
  expect(screen.getByText(/at most 1 column/)).toBeTruthy();
});

test('F-064 closed configuration summarizes warnings and exposes blocking errors', () => {
  const warning = { code: 'warning', severity: 'warning', field: 'encoding', message: 'No categorical columns.' };
  const error = { code: 'error', severity: 'error', message: 'Choose a valid value.' };
  render(<CandidateEditor name="Candidate" issues={[warning, warning, error]} preferred={false}>
    <p>{warning.message}</p>
  </CandidateEditor>);
  const candidate = screen.getByRole('article', { name: 'Candidate' });
  expect(within(candidate).getByText('1 error · 1 warning')).toBeTruthy();
  expect(within(candidate).getAllByText(warning.message)).toHaveLength(1);
  expect(within(candidate).getByText(error.message)).toBeTruthy();
});

const numeric = { type: 'number', minimum: -100, maximum: 100 };
const range = (start, stop, step, limit = 30, parameter = numeric) =>
  generateGridRange(parameter, { start, stop, step }, limit);

test('F-065 generates decimal and descending ranges with exact half-open boundaries', () => {
  expect(range('0.1', '0.4', '0.1').values).toEqual([0.1, 0.2, 0.3]);
  expect(range('3', '-1', '-1', 30, { ...numeric, type: 'integer' }).values).toEqual([3, 2, 1, 0]);
  expect(range('0', '0.3', '0.1').values).toEqual([0, 0.1, 0.2]);
});

test.each([
  ['1', '4', '0'], ['1', '4', '-1'], ['4', '4', '1'], ['1', 'Infinity', '1'],
  ['', '4', '1'], ['0', '100', '0.000000001'], ['99', '105', '1'],
])('F-065 safely rejects invalid or excessive range %s, %s, %s', (start, stop, step) => {
  expect(range(start, stop, step).error).toBeTruthy();
});

test('F-065 rejects fractional inputs for integer parameters and accepts a non-generated stop beyond the maximum', () => {
  const integer = { type: 'integer', minimum: 1, maximum: 20 };
  expect(range('1', '3', '0.5', 30, integer).error).toBeTruthy();
  expect(range('5', '25', '5', 4, integer).values).toEqual([5, 10, 15, 20]);
  expect(range('5', '25', '5', 3, integer).error).toBeTruthy();
});

test('F-065 bounds generation at exactly thirty values and rejects browser precision collisions', () => {
  expect(range('1', '31', '1').values).toHaveLength(30);
  expect(range('1', '32', '1').error).toBeTruthy();
  const large = { ...numeric, maximum: 1e17 };
  expect(range('10000000000000000', '10000000000000006', '1', 30, large).error).toMatch(/precision/);
});
