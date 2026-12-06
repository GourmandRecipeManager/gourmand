import ast
import os
import shutil
import subprocess
from pathlib import Path
from typing import Union

from setuptools import Command, find_packages, setup
from setuptools.command.build_py import build_py
from setuptools.command.develop import develop
from setuptools.command.sdist import sdist

try:
    from setuptools.command.bdist_wheel import bdist_wheel
except ImportError:
    # setuptools < 70.1
    from wheel.bdist_wheel import bdist_wheel

PACKAGE = "gourmand"
PACKAGEDIR = Path("src") / PACKAGE
DATADIR = Path("data")
PODIR = Path("po")
LANGS = sorted(f.stem for f in PODIR.glob("*.po"))
LOCALEDIR = PACKAGEDIR / "data" / "locale"


def get_info(prop: str) -> str:
    with open(PACKAGEDIR / "__version__.py") as versfile:
        content = versfile.read()
    parsed = ast.parse(content)
    for node in parsed.body:
        if not isinstance(node, ast.Assign):
            continue
        for name in node.targets:
            if not isinstance(name, ast.Name):
                continue
            if name.id != prop:
                continue
            if isinstance(node.value, ast.Constant):
                # "String"
                return node.value.value
            elif isinstance(node.value, ast.Call):
                # _("String")
                return node.value.args[0].value
    raise RuntimeError(f"Unable to find {prop} string")


def refresh_metadata(cmd: Command) -> None:
    # distutils remembers what commands are run during a build so that
    # subsequent calls to the command are skipped. This means that metadata is
    # normally only created once even if multiple builds are being done (e.g.,
    # 'python setup.py sdist bdist_wheel'). Since package data is dynamically
    # built depending on the type of build, we need to ensure that any stale
    # metadata is refreshed.
    if cmd.distribution.have_run.get("egg_info", 0):
        cmd.distribution.reinitialize_command("egg_info")
        cmd.run_command("egg_info")


def rmfile(filepath: Union[Path, str]) -> None:
    try:
        os.remove(filepath)
    except FileNotFoundError:
        pass


class BuildI18n(Command):
    description = "Build localized message catalogs"
    user_options = []

    def initialize_options(self):
        # Command subclasses must implement this "abstract" method
        pass

    def finalize_options(self):
        # Command subclasses must implement this "abstract" method
        pass

    def run(self):
        # compile message catalogs to binary format
        msgfmt = shutil.which("msgfmt")
        for lang in LANGS:
            pofile = PODIR / f"{lang}.po"

            mofile = LOCALEDIR / lang / "LC_MESSAGES"
            mofile.mkdir(parents=True, exist_ok=True)
            mofile /= f"{PACKAGE}.mo"

            cmd = [msgfmt, pofile, "-o", mofile]
            if not msgfmt:
                self.warn(f"msgfmt not found, skipping {cmd!r} call ...")
            else:
                subprocess.run(cmd)

        # merge translated strings into various file types
        cachefile = PODIR / ".intltool-merge-cache"
        custom_environment = os.environ.copy()
        custom_environment["LC_ALL"] = "C"
        intltool_merge = shutil.which("intltool-merge")
        cmd = [intltool_merge, "-u", "-c", cachefile, PODIR]

        for infile in DATADIR.rglob("*.in"):
            # trim '.in' extension
            outfile = infile.with_suffix("")

            extension = outfile.suffix
            if "desktop" in extension:
                flag = "-d"
            # TODO: is '.schema' used?
            elif "schema" in extension:
                flag = "-s"
            elif "xml" in extension:
                flag = "-x"
            elif "gourmet-plugin" in extension:
                flag = "-k"
                outfile = PACKAGEDIR / outfile.relative_to(DATADIR)
            else:
                assert False, f"Unknown file type: {infile}"

            full_cmd = cmd + [flag, infile, outfile]
            if not intltool_merge:
                self.warn(f"intltool-merge not found, skipping {full_cmd!r} call ...")
            else:
                subprocess.run(full_cmd)

        rmfile(cachefile)
        rmfile(f"{cachefile}.lock")


class BuildSource(sdist):

    def run(self):
        # Exclude localization files that are created at build time
        # NOTE: We can't use MANIFEST.in for this because these files will then
        # also be excluded from built distributions
        for lang in LANGS:
            mofile = LOCALEDIR / lang / "LC_MESSAGES" / f"{PACKAGE}.mo"
            rmfile(mofile)

        for infile in DATADIR.rglob("*.in"):
            # trim '.in' extension
            outfile = infile.with_suffix("")
            extension = outfile.suffix
            if (
                "desktop" in extension
                or "xml" in extension
                # TODO: is '.schema' used?
                or "schema" in extension
            ):
                # these files aren't moved after they're built
                pass
            elif "gourmet-plugin" in extension:
                outfile = PACKAGEDIR / outfile.relative_to(DATADIR)
            else:
                assert False, f"Unknown file type: {infile}"

            rmfile(outfile)

        refresh_metadata(self)
        super().run()


class BuildWheel(bdist_wheel):

    def run(self):
        self.run_command("build_i18n")
        refresh_metadata(self)
        super().run()


class Develop(develop):

    def run(self):
        self.run_command("build_i18n")
        super().run()


class BuildPy(build_py):

    def run(self):
        self.run_command("build_i18n")
        super().run()


setup(
    name=PACKAGE,
    version=get_info("version"),
    description=get_info("description"),
    long_description=get_info("long_description"),
    long_description_content_type="text/markdown",
    author=get_info("author"),
    maintainer=get_info("maintainer"),
    maintainer_email=get_info("maintainer_email"),
    url=get_info("url"),
    license=get_info("license"),
    package_dir={"": "src"},
    packages=find_packages("src"),
    include_package_data=True,
    data_files=[
        ("share/metainfo", ["data/io.github.GourmandRecipeManager.Gourmand.appdata.xml"]),
        ("share/applications", ["data/io.github.GourmandRecipeManager.Gourmand.desktop"]),
        ("share/icons/hicolor/scalable/apps", ["data/io.github.GourmandRecipeManager.Gourmand.svg"]),
    ],
    install_requires=[
        "beautifulsoup4>=4.10.0",
        'importlib-metadata; python_version<"3.10"',
        "lxml>=4.6.3",
        "pillow>=8.3.2",
        "pygobject>=3.40.1,<=3.50.0",  # Issues with Ubuntu 22.04: https://github.com/beeware/toga/issues/3143
        "sqlalchemy>=2.0.0,<2.1",
        "tomli-w>=1.0.0",
        'tomli; python_version<"3.11"',
        "recipe-scrapers>=14.27.0",
    ],
    extras_require={
        "epub-export": ["ebooklib==0.17.1"],
        "pdf-export": ["reportlab"],
        "spellcheck": ["pyenchant", "pygtkspellcheck"],
    },
    cmdclass={
        "bdist_wheel": BuildWheel,
        "build_i18n": BuildI18n,
        "build_py": BuildPy,
        "develop": Develop,  # TODO: Drop later.
        "sdist": BuildSource,
    },
    entry_points={
        "gui_scripts": [
            "gourmand = gourmand.main:launch_app",
        ]
    },
)
