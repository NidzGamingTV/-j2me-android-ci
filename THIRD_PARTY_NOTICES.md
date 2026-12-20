# Third-Party Notices

RoleDeck's public product identity, Session Hub UI, Game Vault navigation, saved-profile management, and RAM admission policy are maintained in this repository.

The Java ME compatibility and JAR-to-DEX conversion runtime is derived from the open-source project maintained at:

- Source project: https://github.com/nikita36078/J2ME-Loader
- Pinned source revision used by the current build: `4c6da8438d9226973820b3de902f35efc225d952`
- License: Apache License 2.0
- Copyright and attribution notices: retained in the runtime source files and its `LICENSE` file in the generated source workspace.

RoleDeck makes modifications to that runtime for profile-scoped storage, isolated session process lanes, Session Hub integration, and memory-aware launch admission. Modified source files retain their applicable original copyright/license headers; the generated source workspace retains the original license file. The temporary source workspace's product-facing README is replaced with RoleDeck build information, but source-file attribution and license material are not removed.

Other bundled libraries and native components retain their own license notices, which are included in the runtime source distribution and the app's license resources.

This notice identifies code provenance; it does not imply endorsement by the upstream project or its maintainers.
