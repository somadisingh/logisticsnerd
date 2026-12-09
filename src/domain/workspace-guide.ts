export const workspaceStages = {
  business: ['setup', 'item', 'customer', 'supplier', 'location', 'order', 'line', 'submit', 'purchasing'],
  purchasing: ['demand', 'supplier', 'item', 'quote', 'draft', 'line', 'allocation', 'approval', 'receiving'],
  shipping: ['order', 'stock', 'draft', 'items', 'dispatch', 'delivery', 'complete', 'split'],
} as const;
export type WorkspaceWorkflow = keyof typeof workspaceStages;
export type WorkspaceStage<W extends WorkspaceWorkflow> = typeof workspaceStages[W][number];
export type WorkspaceHelp = {
  [W in WorkspaceWorkflow]: {
    workflow: W;
    stage: WorkspaceStage<W>;
    problem?: 'check-form' | 'reservation-limit' | 'dispatch-reference';
  }
}[WorkspaceWorkflow];
