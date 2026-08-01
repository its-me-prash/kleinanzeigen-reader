from setuptools import setup, find_packages

setup(
    name="kleinanzeigen-reader",
    version="2.3.0",
    description=(
        "Read & analyze any kleinanzeigen.de listing — CLI, MCP server, Claude skill and "
        "Python API for AI systems. Dealer detection, damage flags, view counters, price "
        "tracking. Zero dependencies."
    ),
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="its-me-prash",
    license="MIT",
    url="https://github.com/its-me-prash/kleinanzeigen-reader",
    packages=find_packages(),
    py_modules=["mcp_server"],
    python_requires=">=3.8",
    extras_require={
        # Optional — the MCP server for AI systems. The core stays dependency-free.
        "mcp": ["mcp>=1.2.0"],
    },
    entry_points={
        "console_scripts": [
            "kl-read=kl_reader.cli:main",
            "kleinanzeigen-mcp=mcp_server:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Topic :: Internet :: WWW/HTTP :: Indexing/Search",
        "Topic :: Utilities",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Intended Audience :: Developers",
    ],
    keywords=(
        "kleinanzeigen ebay-kleinanzeigen scraper api mcp mcp-server claude-skill "
        "ai-agent llm-tools function-calling dealer-detection price-tracking cars "
        "germany classifieds llms-txt"
    ),
)
