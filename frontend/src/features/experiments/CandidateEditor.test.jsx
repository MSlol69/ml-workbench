import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';

import CandidateEditor from './CandidateEditor';

afterEach(cleanup);

test('F-036 keeps closed candidate warnings visible and retains edits across disclosure', () => {
  const issues = [{ code: 'example', field: 'depth', severity: 'error', message: 'Enter a positive depth.' }];
  const { container, rerender } = render(
    <CandidateEditor name="Tree candidate" description="Grid search: max_depth (2)" issues={issues} preferred={false}>
      <label>Maximum depth<input defaultValue="3" /></label>
    </CandidateEditor>,
  );
  const details = container.querySelector('details');
  expect(details.open).toBe(false);
  expect(screen.getByText('Enter a positive depth.')).toBeTruthy();

  const summary = screen.getByText('Tree candidate').closest('summary');
  fireEvent.click(summary);
  expect(details.open).toBe(true);
  fireEvent.change(screen.getByLabelText('Maximum depth'), { target: { value: '5' } });
  fireEvent.click(summary);
  expect(details.open).toBe(false);
  expect(screen.getByText('Grid search: max_depth (2)')).toBeTruthy();

  // A changed default applies to untouched rows, while a manual close remains in force.
  rerender(
    <CandidateEditor name="Tree candidate" description="Grid search: max_depth (2)" issues={issues} preferred>
      <label>Maximum depth<input defaultValue="3" /></label>
    </CandidateEditor>,
  );
  expect(details.open).toBe(false);
  fireEvent.click(summary);
  expect(screen.getByLabelText('Maximum depth').value).toBe('5');
});
