// The distribution gateway caches weekly bulletins by their URL. Regional preview uses this forwarded header.
window.BulletinClient = { bulletin: '/bulletins/weekly?edition=review', cacheKey: 'URL', regionalPreviewHeader: 'X-Meridian-Preview', previewHost: 'ops-preview.marketplace.test' };
