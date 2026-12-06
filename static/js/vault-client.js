document.querySelector('#vault-search')?.addEventListener('submit', async (event) => {
  event.preventDefault();
  const query = new FormData(event.currentTarget).get('query');
  const response = await fetch('/api/vault/search', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({owner: window.MeridianAccount, query}) });
  const data = await response.json();
  document.querySelector('#vault-results').innerHTML = data.documents.map((doc) => `<article><b>${doc.title}</b><br><span>${doc.body}</span></article>`).join('') || '<p class="muted">No matching documents.</p>';
});
window.VaultClient = { search: '/api/vault/search', queryFormat: 'JSON', ownerField: 'owner', exampleOwner: 'vera.shopper' };
