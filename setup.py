"""Setup script for news-video-highlights."""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

setup(
    name="news-video-highlights",
    version="1.0.0",
    author="News Highlights Team",
    description="Extract and create YouTube Shorts from news videos using AI",
    long_description=long_description,
    long_description_content_type="text/markdown",
    packages=find_packages(),
    python_requires=">=3.8",
    install_requires=[
        "moviepy>=1.0.3",
        "imageio>=2.9.0",
        "imageio-ffmpeg>=0.4.7",
        "numpy>=1.21.0",
        "Pillow>=8.0.0",
    ],
    entry_points={
        "console_scripts": [
            "news-highlights=news_highlights.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)
