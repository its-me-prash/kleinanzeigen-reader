from setuptools import setup, find_packages

setup(
    name="kleinanzeigen-reader",
    version="2.0.0",
    description="Analyze kleinanzeigen.de listings — dealer detection, damage flags, comparison. Zero dependencies.",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="its-me-prash",
    license="MIT",
    url="https://github.com/its-me-prash/kleinanzeigen-reader",
    packages=find_packages(),
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "kl-read=kl_reader.cli:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Internet :: WWW/HTTP :: Indexing/Search",
        "Topic :: Utilities",
    ],
    keywords="kleinanzeigen scraper claude-skill dealer-detection cars germany classifieds",
)
