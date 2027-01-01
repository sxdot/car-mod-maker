#!/data/data/com.termux/files/usr/bin/bash
# Puts Car Mod Maker on an Android phone, in Termux. Run: bash car-mod-maker/install.sh   (again for a new version)
#   --blender   also Blender, in a small Alpine Linux, to make new cars from 3D models (experimental, about 1 GB)
set -e
case "${PREFIX:-}" in *com.termux*) ;; *) echo "This installer is for Termux on Android."; exit 1 ;; esac
here="$(cd "$(dirname "$0")" && pwd)"
app="$PREFIX/opt/car-mod-maker"

echo "== Installing Python and its libraries"
pkg install -y python python-numpy python-pillow
if [ ! -d "$HOME/storage/shared" ]; then
  echo "== Android now asks whether Termux may use your files. Allow it, or the app cannot see your mods."
  termux-setup-storage || true
  sleep 5
fi

echo "== Installing Car Mod Maker"
if [ "$here" != "$app" ]; then
  rm -rf "$app.new"; mkdir -p "$PREFIX/opt"
  cp -r "$here" "$app.new"
  rm -rf "$app"; mv "$app.new" "$app"
fi
cat > "$PREFIX/bin/car-mod-maker" <<END
#!$PREFIX/bin/bash
# keep Android from putting the app to sleep while it works
command -v termux-wake-lock >/dev/null && termux-wake-lock
trap 'command -v termux-wake-unlock >/dev/null && termux-wake-unlock' EXIT
python "$app/car-mod-maker.py" "\$@"
END
chmod +x "$PREFIX/bin/car-mod-maker"

if [ "${1:-}" = "--blender" ]; then
  echo "== Installing Blender in Alpine Linux"
  pkg install -y proot-distro
  proot-distro login alpine -- true 2>/dev/null || proot-distro install alpine
  proot-distro login alpine -- sh -c 'grep -q /community /etc/apk/repositories || sed -n "s#/main#/community#p" /etc/apk/repositories >> /etc/apk/repositories; apk update && apk add blender-headless py3-numpy'
  # Alpine calls it blender-headless. By its full path: Termux's own programs are found in there too, this one among them
  cat > "$PREFIX/bin/blender" <<END
#!$PREFIX/bin/bash
exec proot-distro login alpine -- /bin/sh -c 'for b in /usr/bin/blender-headless /usr/bin/blender; do [ -x "\$b" ] && exec "\$b" "\$@"; done; echo "Blender is not installed in Alpine."; exit 127' blender "\$@"
END
  chmod +x "$PREFIX/bin/blender"
  blender --version | head -1 || { echo "Blender does not start on this phone. Changing finished mods works without it."; }
fi

echo
echo "Done. Start it with:  car-mod-maker"
echo "It opens in your browser. Keep Termux running while you use it."
