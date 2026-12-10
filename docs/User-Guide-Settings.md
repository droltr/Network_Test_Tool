# Settings

Open the settings with **File > Settings**. They apply as soon as you press **Save**; no restart is needed. **Restore defaults** fills the form with the default values but does not save them until you press **Save**. **Cancel** closes the window without changes.

## Language

Choose the language of the application window: **System default** (Turkish when the system language is Turkish, otherwise English), **English** or **Türkçe**. The same choice is in **View > Language**. The window is rebuilt when the language changes, like the theme; a test that is running is stopped after you confirm.

In this version the application window, the built-in help pages and the exported reports follow the interface language. The command line, the AI package instructions and log files stay in English.

## Test targets

The connection checks talk to a few well-known hosts. Change them if those hosts are blocked on your network or you prefer others.

| Setting | Default | Used by |
| --- | --- | --- |
| Internet ping host | `8.8.8.8` | Speed test (latency and bufferbloat), Dashboard, Network health, Troubleshooter, Advanced (Internet address, VPN comparison), and the "Try ... instead" suggestion in Diagnose host |
| Secondary ping host | `1.1.1.1` | Troubleshooter (route check) |
| DNS test name | `google.com` | Dashboard connection path, Diagnose host, Troubleshooter, Advanced (DNS comparison, VPN comparison) |
| Web test address | `http://www.google.com` | Dashboard, Troubleshooter |

Hosts must not be empty or contain spaces. The web address must start with `http://` or `https://` and contain a host name. A wrong value is shown in red next to the field and the window stays open.

## History

- **Keep test results in the local history** (default: on) controls whether finished tests are added to the history. Turning it off does not delete what is already stored.
- The line below shows how many entries are stored.
- **Delete all history...** removes every stored result after you confirm. It cannot be undone. The button is disabled when the history is off.

See the History guide for what is stored.

## Notification area

- **Keep running in the notification area when the window is closed** (default: off).
- **Notify when the connection goes offline** (default: on).

The icon exists only while the first option is on: closing the window then hides it and the app keeps running in the
notification area. The icon's tooltip shows the connection state (Online with the adapter and address, Local network only,
or Offline). The second option shows a message when the connection is lost and when it is back; it has an effect
only while the icon is shown. A click on the icon (on macOS a double click) shows the window again; **Show window** and
**Quit** are in the icon's menu. **File > Exit** (Ctrl+Q) ends the app for good.

Both are disabled with the note "Not available on this system" when the system has no notification area.

## Where settings are stored

Settings are saved in the app's own settings store on your computer (the `General` group of the `NetworkTools / NetworkTestTool` store: the registry on Windows, a settings file on Linux and macOS). The theme, the sidebar choice (**View > Show sidebar**) and the
settings of the pages are kept there too. Nothing is sent anywhere. The history database is a separate file; see [History](User-Guide-History.md).
