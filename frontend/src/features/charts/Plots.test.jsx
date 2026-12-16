import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';

import { BarChart, Matrix } from './Plots';

afterEach(cleanup);

test('F-036 shows bounded comparisons against the full score range', () => {
  const { container } = render(<BarChart title="Final test accuracy" unitInterval
    bars={[{ id: 'a', label: 'Decision tree', value: 0.75 }]} />);

  expect(screen.getByText(new Intl.NumberFormat().format(0.75))).toBeTruthy();
  expect(screen.getByText('1')).toBeTruthy();
  expect(container.querySelector('.bar-track i').style.width).toBe('75%');
});

test('F-036 labels the neutral point of a signed correlation matrix', () => {
  const { container } = render(<Matrix title="Pearson correlation" rows={['x']} columns={['z']}
    correlation cell={() => ({ value: 0, intensity: 0 })} />);

  expect(screen.getByText('Negative')).toBeTruthy();
  expect(screen.getByText('No correlation')).toBeTruthy();
  expect(screen.getByText('Positive')).toBeTruthy();
  expect(container.querySelector('td').dataset.sign).toBe('neutral');
});
