# Install and maintain m_stripemoji

## Check the target

Use the upstream Debian 13 AMD64 build `InspIRCd-4.12.1-deb1`, ABI 4012. Check the intended target locally before installing anything.

```sh
dpkg-query -W -f='${Version} ${Architecture}\n' inspircd
sha256sum /usr/bin/inspircd
```

Expect `4.12.1~deb13u1 amd64` and `f5da9043281c04b7eed746712b8d5985f25bf5af38e182eb2f101fe219df4a79`. Stop on mismatch. Matching major versions alone cannot establish C++ compatibility. Review [module combinations](docs/compatibility.md) first.

## Build and test in isolation

Start in the source root on native AMD64 Linux with rootless Podman, delegated cgroup v2 controllers and Internet access for the image build. Use Bash in a fresh shell. The [Containerfile](tests/irc/Containerfile) pins the base image and checks the package and upstream source. It installs GCC, libstdc++, Python 3 and development headers for the package extras. Debian dependency revisions can change. Record the inventory and compare with the [validated build](docs/milestone-5.md).

```sh
set -euo pipefail
ctx=$(mktemp -d)
cp tests/irc/Containerfile "$ctx/"
podman build --jobs=1 --memory=400m --network=private -t localhost/stripemoji:build "$ctx"
lab=$(podman run -d --network none --cpus=1 --memory=400m --pids-limit=64 \
  --cap-drop=ALL --security-opt=no-new-privileges localhost/stripemoji:build)
trap 'podman rm -f "$lab" >/dev/null' EXIT
podman exec "$lab" mkdir /work/repo
tar -cf - src generated tests | podman exec -i "$lab" tar -xf - -C /work/repo
podman exec "$lab" dpkg-query -W > "$ctx/packages.tsv"
podman exec -w /work/repo "$lab" bash tests/irc/build.sh
podman exec -w /work/repo "$lab" python3 -m unittest -v tests.irc.test_wire tests.irc.test_link
podman cp "$lab:/work/build/modules/m_stripemoji.so" "$ctx/m_stripemoji.so"
sha256sum "$ctx/m_stripemoji.so"
printf 'Build output in %s\n' "$ctx"
podman rm -f "$lab"
trap - EXIT
```

The [build script](tests/irc/build.sh) configures pristine 4.12.1 sources with the package extras, deb1 label and Debian hardening flags. It builds only this module with one job and checks ELF exports, dependencies, binding and ABI. The tests load the object into the packaged daemon on loopback. Keep the output and inventory. Investigate differences from the [recorded checksum](docs/release.md) before use. Never replace the daemon, install a test probe or run upstream `make install`.

## Activate on a staging server first

Transfer only the verified object to a private staging directory on the matching host and verify its hash again. Keep an access-controlled backup of the active configuration and any previous module outside the module directory. Start with a new installation and no existing stripemoji file. From the directory containing the verified object run

```sh
sudo install -o root -g root -m 0644 m_stripemoji.so /usr/lib/inspircd/m_stripemoji.so
```

Add the following once to `/etc/inspircd/inspircd.conf` or an included file using `vi`.

```xml
<module name="stripemoji">
```

Use `/REHASH` as an authorized operator. Check the response, `/MODULES` and the service log (`journalctl -u inspircd.service`). For transient tests use `/LOADMODULE stripemoji` or `/UNLOADMODULE stripemoji`. A rehash reconciles modules with configuration. `/RELOADMODULE stripemoji` reloads a present module and briefly interrupts filtering.

With two ordinary clients verify `A😀B` becomes `AB`, `😀` produces 412 with no delivery, and a NOTICE containing only emoji vanishes silently. Check both directions across a link and test moderation, echo and history in your configuration. Repeat on each ingress. See [troubleshooting](docs/troubleshooting.md) for failures.

## Upgrade, disable or roll back

Drain local clients or hold ingress during the change. Unloading creates an enforcement gap. Remove the configuration entry, rehash and confirm the module is absent. If necessary use `/UNLOADMODULE stripemoji` and verify again. Stop if unloading fails. Never overwrite an object mapped into the running daemon.

For an upgrade, stage the new file with the same ownership and mode under a temporary name in the module directory, then rename it over the inactive object. Restore the configuration entry, rehash and repeat the two-client checks. On failure unload first, restore the saved matching object and configuration, rehash and retest. If there was no prior module, leave the entry absent and move the inactive file out of the directory. Confirm ordinary unfiltered delivery before reopening ingress. Rebuild and revalidate separately for a daemon upgrade.
