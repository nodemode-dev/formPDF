# Connected services

formpdf signs in to outside services the way Claude Code does: the person presses Sign in, their own browser opens the service's page, they sign in there, and the browser comes back to formpdf. Nobody types a key, a secret or an address. The sign-in is kept in the system keychain (Keychain on macOS, Credential Manager on Windows, Secret Service on Linux) and renewed on its own until the person signs out. Where no keychain answers (a Linux desktop without Secret Service), it goes in `~/Formpdf/Connect/<service>.json`, readable by that user only.

For that to work, each service needs one app registration, made once by formpdf's makers, not by the people who use it. Until a build carries the registration, the dialog says the service is not set up yet and nobody can sign in.

## Where the registration goes

`backend/app/services/connect_ids.py` holds the client ids built into formpdf. For a test on one computer, the same values can instead go in `connect.json` in the data folder (`~/Formpdf/connect.json`) or in environment variables, which win over both:

```json
{ "redirectPort": 33617, "netdocuments": { "clientId": "...", "clientSecret": "..." } }
```

| Variable | What it is |
| --- | --- |
| `FORMPDF_NETDOCUMENTS_CLIENT_ID`, `FORMPDF_NETDOCUMENTS_CLIENT_SECRET` | NetDocuments' client id and secret |
| `FORMPDF_DOCUSIGN_CLIENT_ID`, `FORMPDF_DOCUSIGN_ENVIRONMENT` | DocuSign's integration key, and `demo` or `production` |
| `FORMPDF_CONNECT_PORT` | the loopback port the sign-in comes back to, 33617 unless set |

The browser comes back to `http://localhost:33617/<service>/callback`. That exact address is what each registration names as its redirect URI. formpdf listens on 127.0.0.1 at that port only while a sign-in waits (ten minutes at most).

## NetDocuments

1. NetDocuments' developer portal is not self-serve: sign in to support.netdocuments.com, Submit a Request, category API Support, subject "Request Dev Portal account".
2. In the portal, register an application. Redirect URI: `http://localhost:33617/netdocuments/callback`. Scopes: read and edit.
3. Put the client id and secret in `connect_ids.py` (or, for a test, `connect.json`).

NetDocuments hands out a client secret with every registration and asks for it when the sign-in is exchanged, so it ships inside the app and is not secret from someone who unpacks it. If NetDocuments later offers a public client or PKCE for desktop apps, `netdocs.py` is the one place to change.

The person picks their firm's NetDocuments location before signing in: United States, Europe, Germany, Australia or Canada, which selects `vault.netvoyage.com`, `eu.netdocuments.com`, `de.netdocuments.com`, `au.netdocuments.com` or `can.netdocuments.com` and the matching `api.` host.

What it does, all through NetDocuments' REST API v1:

| In formpdf | Call |
| --- | --- |
| File > Open from NetDocuments: cabinets, then PDFs by name or text | `GET /v1/User/cabinets`, `GET /v1/Search/{cabinet}?q=... =11(pdf)` |
| Open a PDF | `GET /v1/Document/{id}/info`, `GET /v1/Document/{id}`, into `~/Formpdf/NetDocuments/<id>/` |
| File > Save to NetDocuments on a PDF that came from there | `PUT /v1/Document/{id}/new` (official version, optional note) |
| File > Save to NetDocuments on any other PDF | `POST /v1/Document/upload` into the chosen cabinet |
| On Windows, a PDF opened through ndOffice | saved in place in the Echo folder, then `POST /v1/Document/checkin` when the path names the document number |

ndOffice: a PDF opened from NetDocuments in another program lands in ndOffice's Echo folder (`%USERPROFILE%\ND Office Echo`, or the `EchoingFolderPath` registry value under `HKCU` or `HKLM\SOFTWARE\NetVoyage\NetDocuments`). ndOffice checks a document in by itself only for programs it knows; for formpdf, Save to NetDocuments saves the file in place and checks it in. When the Echo path does not name a document number, formpdf saves in place and the person checks it in from ndOffice's Activity Center (right-click, Check In).

None of this has run against a real NetDocuments service yet: it was checked against a stand-in that answers like the published API.

## DocuSign

1. Make a free DocuSign developer account at developers.docusign.com. In its eSignature admin, Apps and Keys, choose Add App and Integration Key.
2. Under Authentication, choose Authorization Code Grant and say that the app cannot keep a client secret (a public client). formpdf then signs in with PKCE and ships no secret at all.
3. Add the redirect URI `http://localhost:33617/docusign/callback`. When someone places fields in DocuSign's own page, DocuSign sends the browser back to `http://localhost:33617/docusign/done`, which formpdf answers while that page is open; it needs no registration.
4. Put the integration key in `connect_ids.py` as `"docusign": {"clientId": "...", "environment": "demo"}`. `demo` signs in at account-d.docusign.com, where every envelope is a test that is never legally binding. After DocuSign's Go-Live review the same key works in production: set `"environment": "production"` (account.docusign.com). `FORMPDF_DOCUSIGN_CLIENT_ID` and `FORMPDF_DOCUSIGN_ENVIRONMENT` override both for a test.

What it does, through the eSignature REST API v2.1 on the account the person signs in with (their default account, from `/oauth/userinfo`):

| In formpdf | Call |
| --- | --- |
| File > Send for signature with DocuSign, fields placed here | `POST /envelopes` with status `sent`: the PDF, each signer in order, and a tab at each field the PDF already has |
| The same, fields placed in DocuSign | `POST /envelopes` with status `created`, then `POST /envelopes/{id}/views/sender`, opened in the browser |
| File > DocuSign envelopes | `GET /envelopes/{id}` for each envelope sent from formpdf that is not finished |
| Open signed copy | `GET /envelopes/{id}/documents/combined`, into `~/Formpdf/DocuSign/<envelope>/` and opened in the window |

Fields placed here are the PDF's own: each signature field becomes a Sign Here tab, an empty text field whose name has "initial" an Initial Here tab, and one with "date" (or a date format) a Date Signed tab, at the same place on the same page. Fill Forms and Sign > Request signatures already makes one signature field per signer, and its Send with DocuSign button opens the same dialog. A page that is rotated is not turned: on such a page, place the fields in DocuSign instead.

Like NetDocuments, this was checked against a stand-in that answers like the published API, not against DocuSign itself.

## FormCite

FormCite is the Form family's reference library, a separate app on the same computer. No registration and no internet connection are needed. In Preferences, Plugins, FormCite the person presses Connect, then approves FormPDF in FormCite under Connections. formpdf keeps the token FormCite gives it with its other sign-ins, and asks only 127.0.0.1. Disconnect forgets the token; the person can also remove formpdf's access in FormCite.

| In formpdf | FormCite call |
| --- | --- |
| Edit PDF, Citations, Insert citation | `GET /search`, `POST /document` |
| Insert bibliography, Update citations | `POST /document` |
| Find this PDF in FormCite | `GET /items` and `/items/{id}/attachments`, compared by DOI, file and title |
| Add this PDF to FormCite | `POST /items/from-identifier`, or `POST /items` when there is no DOI; the file is attached in FormCite |

A PDF has one citation style and language. Each citation and bibliography keeps its items in the PDF, so they can be written again in another style or language, on any computer whose open FormCite library has those items.

The window's own routes are under `/api/cite`. `GET /api/cite/spans?doc=ID` lists every citation and bibliography:

```
{"doc": "pdf_...", "style": "apa", "locale": "en-US", "citations": 1, "bibliographies": 0,
 "spans": [{"id": "c...", "kind": "citation", "page": 1, "item": "3eb2283327", "comment": null, "start": 12, "end": 24, "text": "(Roe, 2019)",
            "ids": ["..."], "locators": {}, "style": "apa", "locale": "en-US", "rects": [{"page": 1, "x": 72, "y": 140, "w": 60, "h": 14}]}]}
```

`start` and `end` count characters in the page item's text, its paragraphs joined by line breaks. A bibliography's `text` is its entries joined the same way. `update_citations {locale}` writes them again in another language.
