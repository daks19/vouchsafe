// The five lines a "Try to break it" press answers with, always all five and in this order.
const TITLES = [['tried', 'Tried'], ['failed', 'Failed'], ['caught_by', 'Caught by'], ['recovered', 'Recovered'], ['recorded', 'Recorded']];
export const stressLines = (result) =>
  TITLES.map(([k, title]) => ({ title, text: result?.lines?.[k] || (k === 'recorded' ? 'Nothing new on the case.' : '') }));
