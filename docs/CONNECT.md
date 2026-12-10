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
