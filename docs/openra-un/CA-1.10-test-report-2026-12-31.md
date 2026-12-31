# OpenRA Combined Arms UN 1.10 construction test report

- Environment: isolated Linux x86_64; official CA 1.10 AppImage; embedded .NET CLR 6.0.36; provisioned .NET SDK 6.0.428.
- Automated/static: AirfieldMerge build exit 0; engine and CA patched assemblies compile with 0 errors; Utility map YAML check passed; 8 resolved-rule checks passed; rebuilt AppImage extraction Utility map and 4 actor checks passed.
- Runtime smoke: AppDir and re-extracted AppImage Utility executed successfully.
- Not performed: real skirmish, full legal MIX/content visual run, multiplayer, save/load, AI battle, long-duration performance, and full historical acceptance.
- GUI Xvfb is unavailable in the current environment; prior startup result is kept separate and is not upgraded to a fresh GUI test.
- Interpretation: genuine compiled 1.10 construction build, not final all-requirements release.

Artifact SHA-256:
- AppImage: `709dd9ef433e794293d554f70470d3e073e2b33cf653bef20e35c081c5b2adbf`
- AppDir ZIP: `4ef26820b3f48e95b336fa6a8502af959eac81e1cd881a7a35841ac087dd1f77`
