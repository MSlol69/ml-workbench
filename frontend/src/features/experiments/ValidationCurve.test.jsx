import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, test } from 'vitest';

import TrainingResults from './TrainingResults';
import ValidationCurve from './ValidationCurve';

afterEach(cleanup);

test('REQ-022 slices at the selected parameters and preserves failed numeric positions', () => {
  const score = { train_mean: 0.9, train_std: 0.02, validation_mean: 0.7, validation_std: 0.1 };
  const row = (depth, criterion, failed = false) => ({
    parameters: { depth, criterion }, scores: { accuracy: score }, failed,
  });
  render(<ValidationCurve labels={{ accuracy: 'Accuracy' }} candidate={{
    best_parameters: { depth: 1, criterion: 'gini' }, selection_metric: 'accuracy',
    combinations: [row(1, 'gini'), row(2, 'gini', true), row(10, 'gini'), row(100, 'entropy')],
  }} />);
  const table = within(screen.getByRole('table'));
  expect(table.getAllByRole('row')).toHaveLength(4);
  expect(table.getByText('Failed')).toBeTruthy();
  expect(table.queryByText('100')).toBeNull();
  expect(screen.getByText(/Higher is better/)).toBeTruthy();
  expect([...screen.getByRole('img').querySelectorAll('title')].some((title) => title.textContent.includes('Failed'))).toBe(true);
  const markers = screen.getByRole('img').querySelectorAll('[data-grid-position]');
  expect(Number(markers[1].getAttribute('x1')) - Number(markers[0].getAttribute('x1')))
    .toBeLessThan(Number(markers[2].getAttribute('x1')) - Number(markers[1].getAttribute('x1')));
  fireEvent.change(screen.getByLabelText('Curve parameter'), { target: { value: 'criterion' } });
  expect(table.getByText('gini')).toBeTruthy();
});

test('REQ-014 and REQ-022 default to the selection metric and retain candidate details when sorting', () => {
  const record = (id, name, mean) => ({
    result_id: id, model_id: id, model_name: name, preprocessing_name: 'Raw input', duration: 1,
    selection_metric: 'r2_score', scores: { r2_score: { validation_mean: mean } }, best_parameters: { depth: 2 },
    combinations: [
      { parameters: { depth: 2 }, scores: { r2_score: { validation_mean: mean } }, rank: 1, failed: false },
      { parameters: { depth: null }, scores: {}, rank: null, failed: true },
    ],
  });
  render(<TrainingResults run={{
    snapshot: { configuration: { task: 'regression', validation: { strategy: 'cv', selection_metric: 'r2_score' },
      models: [{ id: 'strong', search_space: { depth: [2, null] } }, { id: 'weak', search_space: { depth: [2, null] } }],
    } },
    training_results: [record('weak', 'Weak model', .1), record('strong', 'Strong model', .8),
      { ...record('unavailable', 'Unavailable model', .95), failure: 'resource' }],
  }} />);
  const comparison = within(screen.getByRole('region', { name: 'Training candidate comparison' }));
  const inspector = screen.getByLabelText('Inspect training candidate');
  expect(screen.getByLabelText('Training comparison metric').value).toBe('r2_score');
  expect(comparison.getAllByRole('row')[1].textContent).toContain('Strong model');
  expect(comparison.getAllByRole('row').at(-1).textContent).toContain('Unavailable model');
  fireEvent.change(inspector, { target: { value: 'strong' } });
  fireEvent.click(comparison.getByRole('button', { name: 'Validation R²' }));
  expect(comparison.getAllByRole('row')[1].textContent).toContain('Weak model');
  expect(comparison.getAllByRole('row').at(-1).textContent).toContain('Unavailable model');
  expect(inspector.value).toBe('strong');
  expect(screen.getByText('2 evaluated combinations · 1 failed')).toBeTruthy();
  expect(screen.getByText('2, None')).toBeTruthy();
  expect(screen.getByLabelText('Curve parameter').value).toBe('depth');
});

test('REQ-022 represents nullable values on discrete positions and states error metric direction', () => {
  render(<ValidationCurve labels={{ mean_absolute_error: 'MAE' }} candidate={{
    best_parameters: { depth: null }, selection_metric: 'mean_absolute_error',
    combinations: [null, 1, 10].map((depth) => ({
      parameters: { depth }, scores: { mean_absolute_error: { train_mean: 4, validation_mean: 5 } },
    })),
  }} />);
  expect(screen.getByText(/Lower is better/)).toBeTruthy();
  expect(screen.getByRole('rowheader', { name: 'None' })).toBeTruthy();
  const plot = screen.getByRole('img');
  expect(plot.textContent).toContain('values in table order');
  const positions = [...plot.querySelectorAll('[data-grid-position]')].map((line) => Number(line.getAttribute('x1')));
  expect(positions[1] - positions[0]).toBe(positions[2] - positions[1]);
});
