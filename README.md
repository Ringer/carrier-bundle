<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/Ringer_Primary-White.svg">
    <img src="assets/Ringer_Primary-Color.svg" alt="Ringer" width="200">
  </picture>
</p>

# Ringer carrier bundle

The network settings Ringer phones run on, published in the open.

The Ringer carrier app for Android (`tel.ringer.carrier`) sets up every phone with a Ringer SIM: its carrier settings (VoLTE, roaming, Wi-Fi calling, MMS) and its APNs. Those settings live here, as one signed file. Phones check for a newer version about once a day and apply it on their own, so a settings change reaches the fleet without a new app release.

Everything a phone is told to do is in this repo, with its history. Nothing here is secret; what makes a bundle trustworthy is Ringer's signature, not where it is hosted.

## How it works

| Path | What it is |
|---|---|
| `android/carrier-bundle.json` | The **live** bundle. Every Ringer phone follows this one. |
| `android/carrier-bundle.json.sig` | Ringer's signature over the exact bytes of the live bundle. |
| `android/test/` | The **test** channel. Lab phones switched to it try a bundle before it goes live. Test bundles carry `"channel": "test"` inside the signed file, so one can never be served as a live bundle. |
| `keys/*.pub.pem` | The public keys the app accepts. The private key is held offline by Ringer and never enters this repo. |
| `scripts/sign.sh`, `scripts/verify.sh` | Sign a bundle (needs the private key) and check one (anyone can). |

A phone applies a bundle only when all of these hold:

- **The signature verifies** against a key the app was built with. An unsigned or altered file is ignored, whoever serves it.
- **Its `version` is higher** than the one the phone runs. Phones never move backwards. To undo a change, publish a newer version with the old values.
- **The app is new enough** (`minAppVersionCode`). A bundle that needs a newer app waits for that app.
- **The phone isn't on a call.** The apply waits until the call ends.
- **The phone keeps service.** If a phone had service before an update and loses it for good afterwards, it puts the previous bundle back on its own and reports why.

## Publishing a change

1. **Edit** `android/test/carrier-bundle.json` first, and raise its `version`. Give every new or changed setting a one-line `why`.
2. **Sign it:** `scripts/sign.sh android/test/carrier-bundle.json`
3. **Open a pull request.** Link the evidence for the change from Ringer's internal rationale document (the detail stays private; the `why` here is the public summary).
4. **Merge, and try it** on lab phones switched to the test channel.
5. **Go live:** copy it to `android/carrier-bundle.json` with a version higher than the live one, remove its `"channel": "test"` line, sign, pull request, merge.
6. **If any setting marked `aosp: both` or `upstream` changed**, regenerate the AOSP submission file (below) and send it to whoever files Ringer's AOSP change.

The `.sig` must be committed in the same commit as the JSON it signs. Change one byte after signing and every phone rejects the file, which is exactly the point.

## Hosting

Phones look at `https://config.ringer.tel/android/` first (GitHub Pages from this repo, custom domain `config.ringer.tel`), then this repo's raw files on GitHub, then the copy built into the app. The newest valid, Ringer-signed version wins; a source that fails is simply skipped.

## AOSP submission file

Ringer also files its carrier settings with Android itself (AOSP CarrierConfig), so phones that ship them work without this app. That file is generated from the live bundle, never edited by hand:

```
python3 -I scripts/aosp_xml.py android/carrier-bundle.json -o carrier_config_carrierid_2717_Ringer-Mobility.xml
python3 -I scripts/aosp_xml.py android/carrier-bundle.json --compare <filed copy>   # exit 1 on any difference
```

Each setting's `aosp` field decides whether it is included: `both` (the app pushes it and AOSP carries it), `upstream` (only AOSP carries it) or `app` (app only, such as handset vendor keys, never included). Where a setting has `upstreamValue`, the AOSP file uses that value. Wi-Fi calling is the current example: AOSP says it's available, and the app holds it off until Ringer's Wi-Fi calling gateway is live.

Tests: `python3 -I -m unittest discover -s tests -v`

## Status

Version 1 is published: today's settings, moved out of the app's code unchanged. The app's built-in copy is a byte-for-byte copy of `android/carrier-bundle.json`. Since app version 0.4.0, phones check for a newer version every day and when a Ringer SIM loads.
