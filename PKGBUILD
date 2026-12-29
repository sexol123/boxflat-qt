# Maintainer: qBoxflat contributors <sexol123@users.noreply.github.com>
pkgname=qboxflat-git
pkgver=0.2.1.r0.g0000000
pkgrel=1
pkgdesc='Qt6/KDE configuration application for Moza sim racing devices'
arch=('any')
url='https://github.com/sexol123/qBoxflat'
license=('GPL-3.0-only')
depends=('python' 'python-pyqt6' 'qt6-svg' 'python-pyserial' 'python-yaml' 'python-evdev' 'python-psutil' 'hicolor-icon-theme')
makedepends=('git')
provides=('qboxflat')
conflicts=('qboxflat')
source=('qboxflat::git+https://github.com/sexol123/qBoxflat.git#branch=main')
sha256sums=('SKIP')

pkgver() {
  cd "$srcdir/qboxflat"
  local app_version commit_count commit
  app_version=$(sed -n 's/^FORK_VERSION = "\([^"]*\)"$/\1/p' boxflat/ui_qt/branding.py)
  commit_count=$(git rev-list --count HEAD)
  commit=$(git rev-parse --short=7 HEAD)
  printf '%s.r%s.g%s' "$app_version" "$commit_count" "$commit"
}

package() {
  cd "$srcdir/qboxflat"
  bash install.sh add-prefix "$pkgdir"
}
