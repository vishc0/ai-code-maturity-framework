from setuptools import setup, find_packages

setup(
    name="ai-code-maturity-framework",
    version="0.1.0",
    description="Transform AI-generated code into production-grade human-maintainable code",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="Your Name",
    author_email="you@example.com",
    url="https://github.com/your-org/ai-code-maturity-framework",
    packages=find_packages(exclude=["example_projects*", "tests*"]),
    python_requires=">=3.9",
    install_requires=[
        "pyyaml>=6.0",
        "click>=8.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "black>=23.0",
            "mypy>=1.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "acmf=cli.ai_maturity_cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Quality Assurance",
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
    ],
)
