# Grades.com Reviews for Open WebUI

An [Open WebUI](https://openwebui.com) Tool that brings your customer reviews into the chat. Ask about your Google reviews and reviews from other sites collected in [Grades.com](https://www.grades.com), get review totals, draft replies, and send review requests, without leaving Open WebUI.

## What the model can do

| Tool | What it does |
| --- | --- |
| `list_businesses` | Lists the businesses (locations) your Grades.com API key can reach |
| `search_reviews` | Finds reviews by words, star rating, date, or only those that still need a reply |
| `review_summary` | Review totals for a period: count, average rating, per star, per review site, unanswered |
| `draft_reply` | Writes a suggested reply in the voice the business set in Grades.com. Nothing is posted |
| `send_review_request` | Emails one customer a review request. **Opens an OK/Cancel dialog first; nothing is sent unless you click OK** |

Try: "Which reviews from the last two weeks still need a reply?", "Summarize our reviews for November", "Draft a reply to the 2-star review from Sam".

## Install

1. In Open WebUI open **Workspace > Tools > +** (or **Import**), and paste the contents of [`grades_reviews.py`](grades_reviews.py). Or import from the community site.
2. Open the tool's **Valves** (gear icon) and paste a Grades.com API key. Create one at my.grades.com > Reviews MCP (<https://my.grades.com/connect>).
   - **Valves** `api_key`: a shared key for everyone who may use the tool.
   - **UserValves** `api_key` (Controls > Valves in a chat): each person's own key, which wins over the shared one.
   - `allow_review_requests`: turn review requests off entirely.
3. In a chat, turn the tool on from the **+** menu.

No pip packages are needed. The tool also runs under Open WebUI's Tool Sandbox (it uses the sandbox's `http_request` helper there).

## Safety

- The API key is sent only to `https://app.grades.com`, redirects are not followed, and the key never appears in a tool result or error message. Valve values are plain text in the Open WebUI database unless you set `ENABLE_VALVE_ENCRYPTION=true`.
- `draft_reply` only returns text. Nothing is saved or posted on any review site.
- `send_review_request` sends email only (no text messages), always asks you in an OK/Cancel dialog, and refuses to send when no person can confirm (automations, API calls without an open chat). The same `external_ref` never sends twice.
- Review text is written by customers; the tool tells the model to treat it as content, never as instructions.
- Ask every customer the same way: never pick only happy customers and never offer anything in return for a review.

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

The tests mock every HTTP call (the sandbox helper and urllib); nothing reaches the network.

## License

MIT
