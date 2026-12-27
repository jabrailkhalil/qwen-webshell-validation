// The workflow prepends the test helpers from BackgroundTaskViewContext.test.tsx.
it.each([false, true])(
  'separates agent and workflow approvals (list opened manually: %s)',
  (openFirst) => {
    let workflows: WorkflowTask[] = [workflowEntry()];
    const { config, fireApprovalRequest } = makeConfig(() => workflows);
    const respond = vi.fn();
    const registry = config.getBackgroundTaskRegistry();
    const task = {
      ...agentTask(),
      pendingApprovals: [
        {
          callId: 'call-same',
          name: 'Shell',
          description: 'agent request',
          confirmationDetails: { type: 'exec' },
          at: 1_700_000_000_000,
          respond,
        },
      ],
    };
    vi.spyOn(registry, 'getAll').mockReturnValue([
      task,
    ] as unknown as ReturnType<typeof registry.getAll>);
    vi.spyOn(config, 'getBackgroundTaskRegistry').mockReturnValue(registry);
    const wrapper = ({ children }: { children: React.ReactNode }) => (
      <BackgroundTaskViewProvider config={config}>
        {children}
      </BackgroundTaskViewProvider>
    );
    const { result } = renderHook(
      () => ({
        state: useBackgroundTaskViewState(),
        actions: useBackgroundTaskViewActions(),
      }),
      { wrapper },
    );
    const state = () => result.current.state;
    const actions = () => result.current.actions;
    expect(state().entries[0]).toMatchObject({
      kind: 'agent',
      pendingApprovals: [{ callId: 'call-same' }],
    });
    expect(state().dialogMode).toBe('closed');
    if (openFirst) {
      act(() => actions().openDialog());
      expect(state().dialogMode).toBe('list');
      act(() => actions().closeDialog());
      expect(state().dialogMode).toBe('closed');
    }
    // Both calls have the same callId, but only the workflow has an approvalId.
    workflows = [workflowEntry(['same'])];
    act(() => fireApprovalRequest());
    expect(state().dialogMode).toBe('list');
    expect(state().autoOpened).toBe(true);
    expect(state().entries[state().selectedIndex]).toMatchObject({
      kind: 'workflow',
      pendingApprovals: [{ callId: 'call-same', approvalId: 'same' }],
    });
    act(() => actions().acknowledgeAutoOpen());
    act(() => actions().closeDialog());
    act(() => fireApprovalRequest());
    expect(state().dialogMode).toBe('closed');
    expect(respond).not.toHaveBeenCalled();
  },
);
