# Linux Driver Bridge 0.6.1

## User interface refresh

- Replaced the dark developer-tool theme with a compact, light Windows-utility appearance inspired by Rufus.
- Adopted a neutral light-grey workspace, white data panels, restrained grey borders and a Windows-style blue action accent.
- Simplified the main window into three clear tabs: Hardware, Driver package and Driver analysis.
- Grouped package import, scaffold generation, offline testing and build checks into a single guided workflow.
- Reduced visual clutter, tightened spacing and improved table readability.
- Removed the duplicate tab-widget insertion from the main layout.

## Verification

- Existing automated tests pass.
- GUI construction test is included but requires the optional PySide6 dependency.
- The GUI could not be launched in the packaging environment because PySide6 is not installed there.
