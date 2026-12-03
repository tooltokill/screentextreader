"""Create the portable Windows package (zip) with Briefcase."""

from pathlib import Path

from platforms.windows_briefcase import WindowsBriefcase


class WindowsBriefcaseZip(WindowsBriefcase):
    """Create portable package for Windows using Briefcase."""

    binary_suffix = ""
    binary_extension = "zip"
    binary_platform = "x86_64-Windows"

    def run_framework(self) -> None:
        self.run(cmd="briefcase create windows app --no-input", cwd=self.PROJECT_PATH)
        self.run(cmd="briefcase build windows app --no-input", cwd=self.PROJECT_PATH)
        # Settings are stored next to the app instead of the registry, if this exists
        portable_flag_file = (
            self.PROJECT_PATH
            / "build"
            / "screentextreader"
            / "windows"
            / "app"
            / "src"
            / "portable"
        )
        Path(portable_flag_file).touch()
        self.run(
            cmd="briefcase package windows app --no-input --adhoc-sign -p zip",
            cwd=self.PROJECT_PATH,
        )
