"""Where PixelPet.app starts. The same program is also its own helper: then macOS counts both as one app, and the
Accessibility permission belongs to the pet alone instead of to a terminal or a Python that other things use too."""
import os
import sys

for name in list(os.environ):          # these can make Qt load plugins from anywhere
    if name.startswith(("QT_", "QML")):
        del os.environ[name]

import browsers  # noqa: E402

if browsers.called(sys.argv):
    sys.exit(browsers.serve())
elif sys.argv[1:2] == ["--hands"]:
    import mac_hands           # by its short name: the package around it would load Qt
    mac_hands.Hands().run()
else:
    import pet
    sys.exit(pet.main())
