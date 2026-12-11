# FX30 idle display blackout

In the tested FX30 guest, `Power Save Start Time` defaults to five minutes.
The firmware clears the OSD when it enters power save. The GPE flush completed
successfully, and RAMFB displayed the resulting black frame. Injected keys
did not wake the display in the observed runs. This does not explain the
separate [message-pool wait](menu-vpool-wait.md).

For long sessions, navigate to **Setup > Power Setting Option > Power Save
Start Time**, select **Off**, and explicitly select **Confirm**: the dialog
initially highlights **Cancel**. Verify that the setting row reads Off.
Reapply on each boot when backup saving is disabled.

The bounded UI runner can attempt this sequence before any explicit `--key`
arguments:

```sh
python3 tools/run-ui.py --power-save-off --name power-save-off
```

Use the default staged UI and timing, with the initial menu state matching
the tested startup. This is a positional sequence, not menu recognition.
Check `after-30.png` for the setting value: mailbox consumption only confirms
that input was delivered, not that the setting changed. `--seconds` still
controls the wait **before** key injection, not an idle hold after the change.

## Evidence

With QEMU 11.1.2 (AArch64 TCG on WSL2), the default-setting runs
`ramfx-cpprobe-20261211-120346-DUmS` and `ramfx-cpprobe-20261211-121604-9uTr`
first captured black frames about 343–344 seconds into their runs. In
`ramfx-cpprobe-20261211-144041-4vnI`, the menu showed Off at 14:43:12 and
the display was still lit in a capture at 14:53, without intervening input.
That comparison used the RAMFX harness. The upstream runner port has a
mocked mailbox test; it has not been verified end to end in QEMU.
