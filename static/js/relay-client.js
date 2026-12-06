// The transport gateway's front parser records Content-Length while the downstream relay accepts chunk-delimited envelopes.
window.RelayClient = { dispatch: '/relay/dispatch', downstreamNote: '/relay/private-note', frontBoundary: 'Content-Length', downstreamBoundary: 'Transfer-Encoding: chunked' };
