# PYTHON IMPORTS
from gettext import bindtextdomain, dgettext, dngettext, gettext, ngettext as gettextPlural, translation
from os.path import join

# ENIGMA IMPORTS
from Components.Language import language
from Tools.Directories import resolveFilename, SCOPE_PLUGINS

PluginLanguageDomain = "SpecialJump"
PLUGINPATH = resolveFilename(SCOPE_PLUGINS, f"Extensions/{PluginLanguageDomain}/")


def localeInit():
	bindtextdomain(PluginLanguageDomain, join(PLUGINPATH, "locale"))


def pluginCatalog():
	# The plugin's own catalogue for the current language ({} without one); gettext caches the file.
	return getattr(translation(PluginLanguageDomain, join(PLUGINPATH, "locale"), fallback=True), "_catalog", {})


def _(txt):
	t = dgettext(PluginLanguageDomain, txt)
	if t == txt and txt not in pluginCatalog():
		# Only strings the plugin does not translate fall back to enigma2's catalogue: a translation
		# equal to the English text (German "Action") must not become enigma2's own one ("Aktion").
		t = gettext(txt)
	return t


def ngettext(singular, plural, n):
	t = dngettext(PluginLanguageDomain, singular, plural, n)
	if t in (singular, plural) and (singular, 0) not in pluginCatalog():
		t = gettextPlural(singular, plural, n)
	return t


localeInit()
language.addCallback(localeInit)

__version__ = "1.0"
