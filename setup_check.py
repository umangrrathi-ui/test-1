#!/usr/bin/env python3
"""
Setup validation script - checks if everything is configured correctly
"""
import sys
import os


def check_python_version():
    """Check Python version"""
    print("Checking Python version...", end=" ")
    if sys.version_info >= (3, 8):
        print(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")
        return True
    else:
        print(f"✗ Python {sys.version_info.major}.{sys.version_info.minor} (need 3.8+)")
        return False


def check_dependencies():
    """Check if required packages are installed"""
    print("\nChecking dependencies...")
    required = [
        'requests',
        'beautifulsoup4',
        'lxml',
        'googlemaps',
        'openpyxl',
        'pandas',
        'tqdm',
        'python-dotenv',
        'fake_useragent',
        'tenacity'
    ]

    missing = []
    for package in required:
        try:
            if package == 'beautifulsoup4':
                __import__('bs4')
            elif package == 'python-dotenv':
                __import__('dotenv')
            else:
                __import__(package)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (missing)")
            missing.append(package)

    return len(missing) == 0, missing


def check_env_file():
    """Check if .env file exists"""
    print("\nChecking configuration files...", end=" ")
    if os.path.exists('.env'):
        print("✓ .env file found")
        return True
    else:
        print("✗ .env file not found")
        print("  → Run: cp .env.example .env")
        return False


def check_api_key():
    """Check if API key is configured"""
    print("Checking API key...", end=" ")
    try:
        from dotenv import load_dotenv
        load_dotenv()

        api_key = os.getenv('GOOGLE_PLACES_API_KEY', '')
        if api_key and api_key != 'your_google_places_api_key_here':
            print(f"✓ API key configured ({api_key[:10]}...)")
            return True
        else:
            print("✗ API key not configured")
            print("  → Edit .env and add your Google Places API key")
            return False
    except Exception as e:
        print(f"✗ Error: {str(e)}")
        return False


def check_directories():
    """Check if required directories exist"""
    print("\nChecking directories...")
    dirs = ['scrapers', 'utils']
    all_exist = True

    for directory in dirs:
        if os.path.exists(directory):
            print(f"  ✓ {directory}/")
        else:
            print(f"  ✗ {directory}/ (missing)")
            all_exist = False

    return all_exist


def check_output_directory():
    """Check/create output directory"""
    print("Checking output directory...", end=" ")
    if not os.path.exists('output'):
        os.makedirs('output')
        print("✓ Created output/ directory")
    else:
        print("✓ output/ directory exists")
    return True


def main():
    """Run all checks"""
    print("=" * 70)
    print("Lead Generation Tool - Setup Validation")
    print("=" * 70)

    checks = [
        ("Python Version", check_python_version()),
        ("Dependencies", check_dependencies()[0]),
        ("Configuration File", check_env_file()),
        ("API Key", check_api_key()),
        ("Directories", check_directories()),
        ("Output Directory", check_output_directory())
    ]

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    all_passed = True
    for check_name, passed in checks:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{check_name:.<50} {status}")
        if not passed:
            all_passed = False

    print("=" * 70)

    if all_passed:
        print("\n🎉 All checks passed! You're ready to generate leads!")
        print("\nTry running:")
        print('  python lead_generator.py -k "coffee shop" -l "San Francisco, CA"')
        return 0
    else:
        print("\n⚠️  Some checks failed. Please fix the issues above.")
        print("\nNeed help? Check:")
        print("  - README.md for detailed instructions")
        print("  - QUICKSTART.md for quick setup guide")
        return 1


if __name__ == "__main__":
    sys.exit(main())
