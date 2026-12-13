/** Example traffic used on the site's explainers. Not measurements. */
export type Tier = 'small' | 'mid' | 'frontier';

export const TIERS: Record<Tier, { label: string; color: string; note: string; rel: number }> = {
  small: { label: 'Small model', color: '#6FB5FC', note: 'fast, cheap, good at short work', rel: 0.06 },
  mid: { label: 'Mid tier', color: '#1766C4', note: 'longer context, light tool use', rel: 0.3 },
  frontier: { label: 'Frontier model', color: '#07080B', note: 'hard reasoning, big code, risk', rel: 1 },
};

export const REQUESTS: { id: string; text: string; tier: Tier }[] = [
  { id: 'r1', text: 'Summarise this ticket', tier: 'small' },
  { id: 'r2', text: 'Classify sentiment', tier: 'small' },
  { id: 'r3', text: 'Translate a UI string', tier: 'small' },
  { id: 'r4', text: 'Extract the invoice date', tier: 'small' },
  { id: 'r5', text: 'Rewrite in a friendlier tone', tier: 'small' },
  { id: 'r6', text: 'Tag this support email', tier: 'small' },
  { id: 'r7', text: 'Title for this thread', tier: 'small' },
  { id: 'r8', text: 'Answer from the FAQ', tier: 'small' },
  { id: 'r9', text: 'Draft a reply with order lookup', tier: 'mid' },
  { id: 'r10', text: 'Explain this 300-line diff', tier: 'mid' },
  { id: 'r11', text: 'SQL for last month’s churn', tier: 'mid' },
  { id: 'r12', text: 'Refactor 2,000 lines of auth middleware', tier: 'frontier' },
  { id: 'r13', text: 'Multi-step agent: reconcile ledgers', tier: 'frontier' },
  { id: 'r14', text: 'Enterprise tier: contract risk review', tier: 'frontier' },
];
