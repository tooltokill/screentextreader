import argparse
import sys

from platforms.windows_briefcase import WindowsBriefcase
from platforms.windows_briefcase_zip import WindowsBriefcaseZip

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="Package ScreenTextReader",
        description="Create prebuilt packages of ScreenTextReader.",
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Development build with version 0.0.1.",
    )
    args = parser.parse_args()

    match sys.platform:
        case "win32":
            WindowsBriefcase().create()
            WindowsBriefcaseZip().create()

        case _:
            raise RuntimeError(
                f"Prebuilt packages are only built for Windows, not '{sys.platform}'."
            )
