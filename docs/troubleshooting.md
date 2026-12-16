<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Troubleshooting

| What you see | What to check |
|---|---|
| "Tandoor refused the token" | The token was deleted or expired, or its scope is only **read**. Make a new one (Settings → API) with **read write**. |
| "Tandoor did not answer at that address" | The address and port as you open Tandoor in a browser, from Home Assistant's network. |
| "Something answered, but not Tandoor's API" | The port is another service's, or Tandoor is behind a path (`http://host/tandoor`): enter that path. |
| The shopping list or meal plan won't change | The token's scope (**read write**), and that its user may edit the space's shopping list and meal plan. |
| `import_recipe`: "No recipe found" | The page has no recipe markup, and no **Ingredients** or **Directions** heading. See [how to write the article](joomla.md#how-to-write-the-article). |
| `import_recipe` from a URL fails | Tandoor opens the page itself: it must reach the site, and some sites refuse it. Copy the page's HTML into `html` instead. |
| The recipe has no picture | Tandoor downloads it itself: the picture's address must be reachable from Tandoor. The action's answer says `image: false`, and the log says why. |
| An action says "More than one Tandoor space" | Give `config_entry_id`. |

The diagnostics (on the integration's entry, ⋮ → Download diagnostics) show what was read, without the token.

[← Back to the README](../README.md)
