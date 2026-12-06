import html
import json
import os
import secrets
import threading
import time
from functools import wraps

from flask import Flask, abort, jsonify, make_response, redirect, render_template, request, session
from jinja2.sandbox import SandboxedEnvironment
from markupsafe import Markup


app = Flask(__name__)
REQUIRED = (
    'FLASK_SECRET_KEY', 'STUDENT_USERNAME', 'STUDENT_PASSWORD',
    'FLAG_INVOICE_IDOR', 'FLAG_DISCOUNT_LOGIC', 'FLAG_BACKUP_DISCLOSURE', 'FLAG_REWARD_RACE',
    'FLAG_CORS', 'FLAG_NOSQL', 'FLAG_CACHE', 'FLAG_SSTI', 'FLAG_OAUTH', 'FLAG_DESYNC',
)
missing = [key for key in REQUIRED if not os.environ.get(key)]
if missing:
    raise RuntimeError('Missing environment variables: ' + ', '.join(missing))

app.secret_key = os.environ['FLASK_SECRET_KEY']
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
FLAGS = {key: os.environ[key] for key in REQUIRED if key.startswith('FLAG_')}
template_engine = SandboxedEnvironment(autoescape=True)
reward_state = {}
reward_lock = threading.Lock()

INVOICES = {
    'INV-1042': {'owner': 'vera.shopper', 'title': 'Workshop membership', 'amount': '$48.00', 'detail': 'Membership renewal — settled.'},
    'INV-8841': {'owner': 'finance.meridian', 'title': 'Meridian supplier reconciliation', 'amount': '$3,480.00', 'detail': 'Private reconciliation record: ' + FLAGS['FLAG_INVOICE_IDOR']},
}
DOCUMENTS = [
    {'owner': 'vera.shopper', 'title': 'Meridian onboarding notes', 'body': 'Welcome to the Spring workshop.'},
    {'owner': 'ops.meridian', 'title': 'Restricted fulfilment review', 'body': 'Fulfilment review record: ' + FLAGS['FLAG_NOSQL']},
]


def esc(value):
    return html.escape(str(value if value is not None else ''))


def page(title, body, section='Marketplace', status=200, scripts=()):
    return make_response(render_template(
        'base.html', title=title, body=Markup(body), section=section,
        user=session.get('market_user'), role=session.get('market_role'), scripts=scripts,
    ), status)


def notice(text, tone=''):
    return '<div class="notice %s">%s</div>' % (tone, text)


def form_token():
    if 'form_token' not in session:
        session['form_token'] = secrets.token_urlsafe(24)
    return session['form_token']


def token_field():
    return '<input type="hidden" name="form_token" value="%s">' % esc(form_token())


def valid_form():
    return secrets.compare_digest(request.form.get('form_token', ''), session.get('form_token', ''))


def workspace_id():
    if 'workspace_id' not in session:
        session['workspace_id'] = secrets.token_urlsafe(12)
    return session['workspace_id']


def require_login(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('market_user'):
            return redirect('/sign-in?next=' + request.path)
        return view(*args, **kwargs)
    return wrapped


def require_ops(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get('market_role') != 'operations':
            return page('Restricted', '<section class="panel narrow"><p class="eyebrow">ACCESS CONTROL</p><h1>Operations workspace only</h1><p class="muted">Your current marketplace role cannot open this record.</p></section>', 'Access', 403)
        return view(*args, **kwargs)
    return wrapped


def card(icon, eyebrow, title, text, href):
    return '<a href="%s" class="service-card"><span class="icon">%s</span><p class="eyebrow">%s</p><h3>%s</h3><p>%s</p><b>Open workspace <em>→</em></b></a>' % (esc(href), icon, esc(eyebrow), esc(title), esc(text))


@app.get('/')
def home():
    cards = ''.join((
        card('▣', 'COMMERCE', 'Checkout desk', 'Review a product order before it is placed.', '/checkout'),
        card('◫', 'RECORDS', 'Invoice archive', 'Retrieve your completed marketplace invoices.', '/invoices'),
        card('◒', 'REWARDS', 'Credit vault', 'Redeem your verified marketplace reward.', '/rewards'),
        card('◇', 'ACCOUNT', 'Identity centre', 'Connect a workplace identity to your profile.', '/identity'),
        card('⌕', 'DOCUMENTS', 'Document vault', 'Search your retained marketplace documents.', '/vault'),
        card('✦', 'CAMPAIGNS', 'Campaign studio', 'Preview a customer message before delivery.', '/campaigns'),
    ))
    body = '''<section class="hero"><div class="hero-copy"><p class="eyebrow">SEMICOLON / MERIDIAN</p><h1>Marketplace<br><em>operations,</em> simplified.</h1><p class="lead">A connected training environment for orders, customer accounts, documents, and delivery operations.</p><div class="actions"><a class="button" href="/sign-in">Open marketplace</a><a class="button ghost" href="/bulletins">Operations bulletin</a></div></div><aside class="hero-panel"><p class="eyebrow">SYSTEM HEALTH</p><h2>Every service is ready for the workshop.</h2><ul><li><i></i> Orders <b>Operational</b></li><li><i></i> Rewards <b>Operational</b></li><li><i></i> Identity <b>Operational</b></li></ul></aside></section><section class="section-head"><div><p class="eyebrow">WORKSPACES</p><h2>Run the day from one place.</h2></div><p class="muted">The portal is designed around normal marketplace tasks—not a challenge menu.</p></section><section class="card-grid">%s</section>''' % cards
    return page('Meridian Marketplace', body, 'Welcome')


@app.route('/sign-in', methods=['GET', 'POST'])
def sign_in():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not (secrets.compare_digest(username, os.environ['STUDENT_USERNAME']) and secrets.compare_digest(password, os.environ['STUDENT_PASSWORD'])):
            return page('Sign in', '<section class="auth-shell"><div class="auth-card">%s<h1>Sign-in unsuccessful</h1><a class="button ghost" href="/sign-in">Try again</a></div></section>' % notice('The marketplace account could not be verified.', 'danger'), 'Identity', 401)
        session.clear()
        session['market_user'] = username
        session['market_role'] = 'shopper'
        workspace_id()
        target = request.args.get('next', '/dashboard')
        return redirect(target if target.startswith('/') else '/dashboard')
    body = '''<section class="auth-shell"><div class="auth-card"><p class="eyebrow">MERIDIAN ACCOUNT</p><h1>Sign in to marketplace</h1><p class="muted">Use the published workshop shopper account to explore services.</p><div class="credential"><span>Workshop account</span><b>%s</b><code>%s</code></div><form method="post" class="stack"><label>Account name<input name="username" required></label><label>Password<input type="password" name="password" required></label><button class="button">Sign in</button></form></div></section>''' % (esc(os.environ['STUDENT_USERNAME']), esc(os.environ['STUDENT_PASSWORD']))
    return page('Sign in', body, 'Identity')


@app.post('/sign-out')
def sign_out():
    session.clear()
    return redirect('/')


@app.get('/dashboard')
@require_login
def dashboard():
    body = '''<section class="page-head compact"><p class="eyebrow">MARKETPLACE WORKSPACE</p><h1>Good morning, Vera.</h1><p class="lead">Your account, recent activity, and operations tools are ready.</p></section><section class="metric-grid"><article><span>Current orders</span><b>2</b><small>One awaiting fulfilment</small></article><article><span>Reward credit</span><b>1</b><small>Ready to redeem</small></article><article><span>Profile status</span><b>Verified</b><small>Identity review complete</small></article></section><section class="card-grid">%s%s%s%s%s</section>''' % (
        card('◫', 'RECORDS', 'Invoice archive', 'Review your marketplace invoices.', '/invoices'),
        card('▣', 'ORDERS', 'Checkout desk', 'Price a controlled workshop item.', '/checkout'),
        card('◒', 'REWARDS', 'Credit vault', 'Redeem your single-use reward.', '/rewards'),
        card('⌕', 'DOCUMENTS', 'Document vault', 'Search account documents.', '/vault'),
        card('◇', 'IDENTITY', 'Identity centre', 'Manage workplace identity links.', '/identity'),
    )
    return page('Marketplace dashboard', body, 'Workspace')


@app.get('/invoices')
@require_login
def invoices():
    own = [(ref, data) for ref, data in INVOICES.items() if data['owner'] == session['market_user']]
    rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td><a href="/invoices/%s">Open</a></td></tr>' % (esc(ref), esc(data['title']), esc(data['amount']), esc(ref)) for ref, data in own)
    body = '<section class="page-head"><p class="eyebrow">INVOICE ARCHIVE</p><h1>Completed invoices</h1><p class="lead">Download and review invoices issued to your marketplace account.</p></section><section class="data-panel"><table><thead><tr><th>Reference</th><th>Invoice</th><th>Amount</th><th></th></tr></thead><tbody>%s</tbody></table></section><p class="quiet-link"><a href="/static/js/invoice-client.js">Invoice client resources</a></p>' % rows
    return page('Invoice archive', body, 'Records')


@app.get('/invoices/<reference>')
@require_login
def invoice(reference):
    item = INVOICES.get(reference)
    if not item:
        abort(404)
    # Deliberate CTF IDOR: the document is retrieved without a per-invoice owner check.
    body = '<section class="panel narrow"><p class="eyebrow">INVOICE %s</p><h1>%s</h1><p class="lead">%s</p><p>%s</p><p><a class="button ghost" href="/invoices">Return to archive</a></p></section>' % (esc(reference), esc(item['title']), esc(item['amount']), esc(item['detail']))
    return page('Invoice record', body, 'Records')


@app.route('/checkout', methods=['GET', 'POST'])
@require_login
def checkout():
    result = ''
    if request.method == 'POST':
        if not valid_form():
            abort(403)
        product = request.form.get('product')
        try:
            computed_total = float(request.form.get('computed_total', '0'))
        except ValueError:
            computed_total = -1
        if product != 'MKT-RESTRICTED':
            abort(400)
        # Deliberate CTF logic flaw: the order service trusts the browser's calculation.
        if 0 < computed_total < 75:
            result = notice('Restricted-order review reference: <code>%s</code>' % esc(FLAGS['FLAG_DISCOUNT_LOGIC']), 'success')
        else:
            result = notice('The reviewed item requires its standard workshop price.', 'danger')
    body = '''<section class="page-head"><p class="eyebrow">CHECKOUT DESK</p><h1>Review your order</h1><p class="lead">Confirm a workshop product before it moves to fulfilment.</p></section><section class="split"><article class="panel"><p class="eyebrow">ORDER ITEM</p><h2>Restricted catalogue badge</h2><p class="muted">MKT-RESTRICTED · Controlled workshop item</p><strong class="price">$480.00</strong><p class="muted">Eligible account discounts are calculated before submission.</p></article><form method="post" class="panel stack">%s<input type="hidden" name="product" value="MKT-RESTRICTED"><label>Order note<input name="note" value="Workshop delivery"></label><label>Promotion code<input name="promotion" value="WELCOME10"></label><input type="hidden" name="computed_total" value="432.00"><button class="button">Place reviewed order</button>%s</form></section><p class="quiet-link"><a href="/static/js/checkout-client.js">Checkout client resources</a></p>''' % (token_field(), result)
    return page('Checkout desk', body, 'Orders')


@app.route('/rewards', methods=['GET', 'POST'])
@require_login
def rewards():
    key = workspace_id()
    state = reward_state.setdefault(key, {'redeemed': 0, 'issued': False})
    result = ''
    if request.method == 'POST':
        if not valid_form():
            abort(403)
        # Deliberate CTF TOCTOU flaw: check/issue/update are not one atomic operation.
        if not state['issued']:
            time.sleep(0.30)
            state['issued'] = True
            state['redeemed'] += 1
            result = notice('A priority delivery reward was issued.', 'success')
        else:
            result = notice('This reward has already been used.', 'danger')
    if state['redeemed'] > 1:
        result += notice('Reward reconciliation reference: <code>%s</code>' % esc(FLAGS['FLAG_REWARD_RACE']), 'success')
    body = '''<section class="page-head"><p class="eyebrow">REWARD VAULT</p><h1>Priority delivery credit</h1><p class="lead">Redeem one verified credit for a workshop delivery.</p></section><section class="split"><article class="panel reward"><p class="eyebrow">AVAILABLE CREDIT</p><strong>1</strong><span>single-use delivery reward</span><p class="muted">Issued rewards: %s</p></article><form method="post" class="panel stack">%s<p class="eyebrow">REDEEM</p><h2>Issue priority reward</h2><p class="muted">A verified reward can be issued once per account.</p><button class="button">Redeem delivery credit</button>%s</form></section><p class="quiet-link"><a href="/static/js/reward-client.js">Reward client resources</a></p>''' % (state['redeemed'], token_field(), result)
    return page('Reward vault', body, 'Rewards')


@app.get('/billing')
@require_login
def billing():
    body = '''<section class="page-head"><p class="eyebrow">BILLING OVERVIEW</p><h1>Account balance</h1><p class="lead">View your current marketplace credit and settlement status.</p></section><section class="panel narrow"><p class="eyebrow">AVAILABLE CREDIT</p><h2>$72.00</h2><p class="muted">Your account is settled through the current workshop period.</p></section><p class="quiet-link"><a href="/static/js/billing-client.js">Billing client resources</a></p>'''
    return page('Billing overview', body, 'Billing')


@app.get('/api/billing/overview')
@require_login
def billing_api():
    origin = request.headers.get('Origin', '')
    payload = {'account': session['market_user'], 'available_credit': 72, 'settlement': 'current'}
    response = jsonify(payload)
    # Deliberate CTF CORS flaw: substring matching accepts attacker-controlled lookalike origins.
    if origin and 'marketplace.test' in origin:
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        payload['cross_origin_review'] = FLAGS['FLAG_CORS']
        response = make_response(json.dumps(payload), 200)
        response.headers['Content-Type'] = 'application/json'
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    return response


@app.route('/vault', methods=['GET'])
@require_login
def vault():
    body = '''<section class="page-head"><p class="eyebrow">DOCUMENT VAULT</p><h1>Retained documents</h1><p class="lead">Search notes kept with your marketplace account.</p></section><section class="panel narrow"><p class="eyebrow">DOCUMENT SEARCH</p><form id="vault-search" class="stack"><label>Search terms<input name="query" value="onboarding"></label><button class="button">Search documents</button></form><div id="vault-results" class="result-space"></div></section><p class="quiet-link"><a href="/static/js/vault-client.js">Document client resources</a></p>'''
    return page('Document vault', body, 'Documents', scripts=('vault-client.js',))


@app.post('/api/vault/search')
@require_login
def vault_search():
    payload = request.get_json(silent=True) or {}
    owner = payload.get('owner', session['market_user'])
    query = str(payload.get('query', '')).lower()
    # Deliberate CTF NoSQL-style flaw: a Mongo-like operator object is accepted as an owner query.
    if isinstance(owner, dict) and '$ne' in owner:
        matching = [document for document in DOCUMENTS if document['owner'] != owner['$ne']]
    elif isinstance(owner, str):
        matching = [document for document in DOCUMENTS if document['owner'] == owner]
    else:
        matching = []
    matching = [document for document in matching if query in (document['title'] + ' ' + document['body']).lower()]
    return jsonify({'documents': matching})


@app.get('/bulletins')
def bulletins():
    body = '''<section class="page-head"><p class="eyebrow">OPERATIONS BULLETIN</p><h1>Fulfilment and delivery briefings</h1><p class="lead">Read the current shared update prepared by Meridian operations.</p></section><section class="panel narrow"><p class="eyebrow">WEEKLY BRIEF</p><h2>Current distribution bulletin</h2><p class="muted">The briefing is delivered through the marketplace gateway for efficient regional distribution.</p><a class="button" href="/bulletins/weekly?edition=review">Open current bulletin</a></section><p class="quiet-link"><a href="/static/js/bulletin-client.js">Bulletin delivery resources</a></p>'''
    return page('Operations bulletin', body, 'Bulletins')


@app.get('/bulletins/weekly')
def weekly_bulletin():
    preview = request.headers.get('X-Meridian-Preview', '')
    extra = ''
    if preview == 'ops-preview.marketplace.test':
        extra = notice('Shared gateway review reference: <code>%s</code>' % esc(FLAGS['FLAG_CACHE']), 'success')
    body = '<section class="page-head compact"><p class="eyebrow">WEEKLY BRIEF / %s</p><h1>Distribution update</h1><p class="lead">All workshop fulfilment services remain on schedule.</p></section><section class="panel narrow"><p>Regional carrier handoff is complete. The next internal review is scheduled for Friday.</p>%s</section>' % (esc(request.args.get('edition', 'current')), extra)
    response = page('Weekly bulletin', body, 'Bulletins')
    response.headers['Cache-Control'] = 'public, max-age=300'
    return response


@app.route('/campaigns', methods=['GET', 'POST'])
@require_login
def campaigns():
    rendered = ''
    template = request.form.get('template', 'Hello {{ recipient }}, your Meridian order is on its way.')
    if request.method == 'POST':
        try:
            # Deliberate CTF SSTI: user-controlled text is evaluated as a server template.
            rendered = template_engine.from_string(template).render(recipient='Vera', campaign={'preview_token': FLAGS['FLAG_SSTI']})
        except Exception as error:
            rendered = 'Template preview could not be generated: ' + esc(error)
    body = '''<section class="page-head"><p class="eyebrow">CAMPAIGN STUDIO</p><h1>Customer message preview</h1><p class="lead">Prepare a delivery update before it is sent to a customer.</p></section><section class="split"><form method="post" class="panel stack"><p class="eyebrow">MESSAGE TEMPLATE</p><label>Message body<textarea name="template">%s</textarea></label><button class="button">Generate preview</button></form><section class="panel"><p class="eyebrow">PREVIEW</p><div class="email-preview">%s</div></section></section><p class="quiet-link"><a href="/static/js/campaign-client.js">Campaign client resources</a></p>''' % (esc(template), esc(rendered) if rendered else '<p class="muted">Create a preview to see the rendered message.</p>')
    return page('Campaign studio', body, 'Campaigns')


@app.get('/identity')
@require_login
def identity():
    body = '''<section class="page-head"><p class="eyebrow">IDENTITY CENTRE</p><h1>Connected workplace identity</h1><p class="lead">Link a CampusID account to receive shared marketplace access.</p></section><section class="split"><section class="panel"><p class="eyebrow">LOCAL ACCOUNT</p><h2>%s</h2><p class="muted">Marketplace role: %s</p></section><form method="post" action="/identity/link/start" class="panel stack">%s<p class="eyebrow">CAMPUSID</p><h2>Link workplace identity</h2><p class="muted">Open the CampusID consent screen to connect your account.</p><button class="button">Continue with CampusID</button></form></section><p class="quiet-link"><a href="/static/js/identity-client.js">Identity client resources</a></p>''' % (esc(session['market_user']), esc(session['market_role']), token_field())
    return page('Identity centre', body, 'Identity')


@app.post('/identity/link/start')
@require_login
def identity_start():
    if not valid_form():
        abort(403)
    state = secrets.token_urlsafe(16)
    session['oauth_state'] = state
    return redirect('/identity/provider/authorize?state=' + state)


@app.get('/identity/provider/authorize')
@require_login
def provider_authorize():
    state = request.args.get('state', '')
    if not secrets.compare_digest(state, session.get('oauth_state', '')):
        abort(403)
    return redirect('/identity/link/callback?state=%s&code=campusid-shopper-grant&target=%s' % (state, session['market_user']))


@app.get('/identity/link/callback')
@require_login
def identity_callback():
    state = request.args.get('state', '')
    code = request.args.get('code', '')
    target = request.args.get('target', '')
    if not secrets.compare_digest(state, session.get('oauth_state', '')):
        abort(403)
    # Deliberate CTF OAuth linking flaw: the callback trusts a browser-controlled target and grant pairing.
    if code == 'campusid-operations-grant' and target == 'ops.meridian':
        session['market_user'] = target
        session['market_role'] = 'operations'
        return redirect('/operations')
    return page('Identity linked', '<section class="panel narrow"><p class="eyebrow">IDENTITY CENTRE</p><h1>CampusID linked</h1><p>Your standard workplace identity has been connected to this account.</p><p><a class="button ghost" href="/identity">Return to identity centre</a></p></section>', 'Identity')


@app.get('/operations')
@require_ops
def operations():
    return page('Operations workspace', '<section class="page-head compact"><p class="eyebrow">MERIDIAN OPERATIONS</p><h1>Fulfilment control room</h1><p class="lead">Your operations identity is active.</p></section><section class="panel narrow"><p class="eyebrow">IDENTITY REVIEW</p><h2>Privileged workflow record</h2>%s</section>' % notice('Identity-link review reference: <code>%s</code>' % esc(FLAGS['FLAG_OAUTH']), 'success'), 'Operations')


@app.get('/transport')
def transport():
    body = '''<section class="page-head"><p class="eyebrow">MERIDIAN TRANSPORT</p><h1>Relay diagnostic</h1><p class="lead">A controlled service for validating request delivery through the marketplace gateway.</p></section><section class="panel narrow"><p class="eyebrow">RELAY ENDPOINT</p><h2>Dispatch a diagnostic envelope</h2><p class="muted">Transport messages use the relay endpoint for internal delivery validation.</p><form method="post" action="/relay/dispatch"><label>Message<input name="message" value="normal relay diagnostic"></label><button class="button">Dispatch envelope</button></form></section><p class="quiet-link"><a href="/static/js/relay-client.js">Relay client resources</a></p>'''
    return page('Transport relay', body, 'Transport')


@app.post('/relay/dispatch')
def relay_dispatch():
    return page('Relay dispatch', '<section class="panel narrow"><p class="eyebrow">TRANSPORT RELAY</p><h1>Envelope delivered</h1><p>The diagnostic relay accepted one normal message.</p></section>', 'Transport')


@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    return response


@app.errorhandler(404)
def missing_page(_error):
    return page('Page unavailable', '<section class="panel narrow"><p class="eyebrow">404</p><h1>That page is unavailable.</h1><p class="muted">Return to Meridian Marketplace.</p><a class="button" href="/">Return home</a></section>', 'Marketplace', 404)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, threaded=True)
