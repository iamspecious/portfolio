// proxy/worker.js: a small go-between that lets our AI tools reach Claude.
//
// What it does: takes a request from one of our tool pages, passes it to
// Anthropic (the company that makes Claude), and passes the answer back.
//
// Why it exists: browsers have a safety rule called CORS. It stops a page on one
// website from reading answers from another, unless that other site says it's
// allowed. Before sending, the browser asks permission with a short "preflight"
// request. When our pages asked Anthropic directly, permission was refused. This
// file isn't a web page, so the rule doesn't apply to it. It can fetch the answer
// and add the permission our pages need.
//
// What it connects to: it runs at Cloudflare, a company that runs small programs
// like this, at https://anthropic-proxy.work-specious.workers.dev. Most of the AI
// tool pages in this repo send their requests there. creator-tool.html and
// faq-chatbot.html ask Anthropic directly instead. This copy is a record.
// Changing it here changes nothing until it's also put live at Cloudflare.
//
// Keys: a visitor types their own API key (a password for using Claude from code)
// into the tool page. It passes through here to Anthropic. This file doesn't save
// or log it.

export default {
  async fetch(request) {
    // The permissions we add to every answer. A header is a label sent along with a
    // request or an answer. These say: any site may ask ("*"), these are the kinds
    // of request allowed, and these are the labels a request may carry.
    const corsHeaders = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, x-api-key, anthropic-version, anthropic-dangerous-direct-browser-calls',
    };

    // "OPTIONS" is the preflight, the browser asking permission. Say yes and stop.
    // 204 means "fine, and there's nothing more to send".
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders });
    }

    // Pass the real request to Anthropic, with the visitor's key and the version of
    // their service we want. We pick out only the labels we need and leave the rest.
    const response = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-api-key': request.headers.get('x-api-key') || '',
        'anthropic-version': request.headers.get('anthropic-version') || '2023-06-01',
      },
      body: request.body,
    });

    // Pass the answer back just as it came, errors included, with our permissions
    // added. "..." copies every label from corsHeaders into this list.
    return new Response(response.body, {
      status: response.status,
      headers: { 'content-type': 'application/json', ...corsHeaders },
    });
  },
};
