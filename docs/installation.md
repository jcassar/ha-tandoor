<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Installation and setup

You need Home Assistant 2026.2 or newer, and Tandoor Recipes 2.x on your network (written for 2.7).

## 1. Make a token in Tandoor

In Tandoor, open your name at the top right → **Settings → API**, then **New**. Give it the scope **read write**
(read is enough for the sensors and calendar, but not for the shopping list, the meal plan or imports) and a far
expiry date. Copy the token: Tandoor shows it once.

The integration does what that user may do, in that user's space. A token of a user of its own, made for Home
Assistant, keeps its changes apart in Tandoor's history.

## 2. Install the integration

### From the Marketplace

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jcassar&repository=ha-tandoor&category=integration)

Or by hand: open **Marketplace**, choose **Add from link**, and enter `https://github.com/jcassar/ha-tandoor`.
Then open **Tandoor Recipes** and select **Install**, and restart Home Assistant.

### By hand

Copy `custom_components/tandoor` into your Home Assistant's `config/custom_components/` folder, and restart
Home Assistant.

## 3. Add your Tandoor

**Settings → Devices & services → Add integration → Tandoor Recipes**, then enter:

| Field | What to enter |
|---|---|
| URL | Tandoor's address as you open it in a browser: `http://192.168.1.10:8080`. A trailing `/api` is dropped. |
| API token | The token from step 1. |

The entry is named after your Tandoor space. Its device is under **Settings → Devices & services → Tandoor
Recipes**.

## A new token or address

- When Tandoor refuses the token (it expired, or was deleted), Home Assistant asks for a new one: **Settings →
  Repairs**, or the integration's entry.
- To change the address or the token yourself: on the integration's entry, open the **⋮** menu and choose
  **Reconfigure**. It must stay the same Tandoor space. The entities keep their names and history.

## Removing it

Delete the integration's entry: its device and entities go with it. Then remove **Tandoor Recipes** from the
Marketplace, or delete `custom_components/tandoor`, and delete the token in Tandoor.

[← Back to the README](../README.md)
