"""Create the Windows installer with Briefcase."""

from platforms.utils import BuilderBase, bundle_tesseract_windows_ub_mannheim


class WindowsBriefcase(BuilderBase):
    """Create prebuilt package for Windows using Briefcase."""

    binary_suffix = ""
    binary_extension = "msi"
    binary_platform = "x86_64-Windows"

    def bundle_tesseract(self) -> None:
        """Download tesseract binaries including dependencies into resource path."""
        if (self.TESSERACT_PATH / "tesseract.exe").exists():
            return
        bundle_tesseract_windows_ub_mannheim(self)

    def run_framework(self) -> None:
        # The "app" format uses Briefcase's prebuilt launcher, so no C++ / .NET
        # build tools are needed.
        self.run(cmd="briefcase create windows app --no-input", cwd=self.PROJECT_PATH)
        self.run(cmd="briefcase build windows app --no-input", cwd=self.PROJECT_PATH)
        self.run(
            cmd="briefcase package windows app --no-input --adhoc-sign",
            cwd=self.PROJECT_PATH,
        )

    def install_system_deps(self) -> None: ...

    def pre_framework(self) -> None:
        self.bundle_tesseract()
