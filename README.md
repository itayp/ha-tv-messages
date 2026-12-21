# TV Messages for Home Assistant

Show a text message on the TVs in your home from a dashboard, from your phone, or from an automation. TVs that are off are skipped, and you're told so.

| TV platform | Status | Needs an app on the TV? |
|---|---|---|
| LG webOS | Supported (v0.1) | No |
| Android TV / Google TV / Fire TV | Planned | Yes |
| Samsung Tizen | Planned | Yes |
| Apple TV | Not possible: Apple TV can't show text from Home Assistant | n/a |

## Install

1. **Set up your TV's integration** in Home Assistant first. For LG, that's [LG webOS TV](https://www.home-assistant.io/integrations/webostv).
2. **Install TV Messages from HACS.** HACS → ⋮ → *Custom repositories* → add `https://github.com/itayp/ha-tv-messages`, type *Integration*. Then search for **TV Messages**, download it, and restart Home Assistant.
3. **Add it:** Settings → Devices & services → *Add integration* → **TV Messages**. Tick your TVs. The last screen shows your phone webhook URL. You can see it again under *Configure*.
4. **Add the card:** edit a dashboard → *Add card* → **TV Messages**. You don't need to add a resource or write YAML; the integration loads the card for you.
5. **Test it:** turn the TV on, type a message in the card, and press *Send*.

## What you get

- **TV Messages card**: a text box, TV checkboxes (TVs that are off are greyed out) and a *Send* button. It tells you what happened, e.g. "Sent to LG TV. Bedroom TV is off."
- **Action `tv_messages.send`** with `message` and, if you want, `tvs`. It fails with the reason if no TV got the message. It can also return a response (`sent`, `off`, `failed`, `summary`).
- **Notify entities**: `notify.tv_messages_<tv>` for each TV, and `notify.tv_messages_all_tvs` if you have more than one. Use them with `notify.send_message` in automations.
- **A phone webhook** (local network only). Unlike a plain HA webhook automation, it replies with a sentence saying what happened.

### Automation example

```yaml
action: notify.send_message
target:
  entity_id: notify.tv_messages_all_tvs
data:
  message: "Someone is at the door"
```

## Phones

The webhook only works on your home Wi-Fi, and its URL works like a password: anyone on your network who has it can put text on your TVs.

It takes a `POST` with JSON `{"message": "Dinner is ready"}`. Add `"tv": "LG TV"` (a TV's name) to send to one TV. A plain-text body works too.

**iPhone (Shortcuts):** *Ask for Input* → *Get Contents of URL* (Method POST, Request Body JSON, key `message` = *Provided Input*) → *Show Result*. *Show Result* shows the reply, e.g. "The TV is off." Give the Shortcut a name Siri won't confuse with a built-in app. Don't use "message", "send", "call" or "play"; "TV note" works.

> The Home Assistant iOS app's Shortcuts action can crash when you open its action picker, which is why this uses *Get Contents of URL*.

**Android:** the [HTTP Shortcuts](https://http-shortcuts.rmy.ch/) app can make the same POST from a home-screen shortcut.

## Troubleshooting

| You see | What to do |
|---|---|
| "No supported TVs found" when adding the integration | Set up your TV's own integration first (step 1). |
| "LG TV is off." | Turn the TV on. If it's on and HA still shows it as off, check the LG webOS TV integration. |
| The card isn't in the card picker | Restart Home Assistant after installing, then reload the browser (clear the cache on phones). |
| The phone gets no reply or a 405 error | Use POST, and be on your home Wi-Fi. |
| Some newer LG models don't show toasts | This is a [known webOS issue](https://community.home-assistant.io/t/lg-webos-notifications-not-working-through-automation-or-script/1000521). Check that the TV's built-in `notify` from the webOS integration works. |
