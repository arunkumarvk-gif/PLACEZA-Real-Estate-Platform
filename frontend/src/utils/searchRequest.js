export function createLatestSearchRequest() {
  let latestRequestId = 0;
  let activeController = null;

  return {
    async run(request) {
      const requestId = ++latestRequestId;
      activeController?.abort();
      let controller = null;

      try {
        controller = new AbortController();
        activeController = controller;
        const data = await request(controller.signal);
        if (requestId !== latestRequestId) return { status: 'stale' };
        return { status: 'success', data };
      } catch (error) {
        if (requestId !== latestRequestId || controller?.signal.aborted) {
          return { status: 'stale' };
        }
        return { status: 'error', error };
      } finally {
        if (requestId === latestRequestId) activeController = null;
      }
    },

    cancel() {
      latestRequestId += 1;
      activeController?.abort();
      activeController = null;
    },
  };
}

export function getSearchViewState({ loading, error, results }) {
  if (loading) return 'loading';
  if (error) return 'error';
  return results.length === 0 ? 'empty' : 'results';
}
