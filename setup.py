from setuptools import setup, find_packages
from pathlib import Path

NAME = "bb2viewer"
PACKAGE = "BB2Viewer"

readme = ""
readme_path = Path(__file__).with_name("README.md")
if readme_path.exists():
    readme = readme_path.read_text(encoding="utf-8")

setup(
    name=NAME,
    version="0.1.0",
    description="Beauto Balancer 2 Tuner (Python tkinter GUI + CWRC wrapper)",
    long_description=readme,
    long_description_content_type="text/markdown",
    author="",
    url="",
    license="MIT",
    packages=find_packages(exclude=("tests", "docs")),
    include_package_data=True,
    install_requires=[],  # 依存なし（標準ライブラリのみ）
    python_requires=">=3.8",
    entry_points={
        # どちらでも起動可能：
        #  - python -m BB2Viewer
        #  - bb2viewer
        "console_scripts": [
            "bb2viewer=BB2Viewer.__main__:main",
        ]
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "Operating System :: Microsoft :: Windows",
        "Environment :: Win32 (MS Windows)",
        "Intended Audience :: Developers",
        "Topic :: Scientific/Engineering",
        "License :: OSI Approved :: MIT License",
    ],
)
