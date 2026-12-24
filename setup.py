from re import search
from setuptools import setup
import setup_translate

pkg = 'Extensions.SpecialJump'
# The recipes copy usr/lib as it is, so the plugin is kept in the folder of the image.
folder = 'usr/lib/enigma2/python/Plugins/Extensions/SpecialJump'
with open(f'{folder}/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

setup(name='enigma2-plugin-extensions-specialjump',
       version=version,
       description="Fast manual skipping of commercials, fast zapping and more.",
       package_dir={pkg: folder},
       packages=[pkg],
       package_data={pkg: ['*.png', 'images/*.png', 'buttons/*.png', '*.xml', '*.txt', 'locale/*/LC_MESSAGES/*.mo']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
