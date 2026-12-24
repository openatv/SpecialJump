#!/bin/bash
# Script to generate po files outside of the normal build process
#
# Pre-requisite:
# The following tools must be installed on your system and accessible from path
# find, xgettext, sed (gsed on macOS), python, msguniq, msgmerge, msgattrib, msgfmt, msginit
#
# Run this script from within the locale folder.
#
# Author: Pr2 for OpenPLi Team, jbleyel
# Version: 2.0
#          2.1 - as updateallpo.sh 1.3 of ServiceApp / E2iPlayer: check for the
#                gettext tools up front; msgmerge --no-fuzzy-matching (no guessed
#                translations); no source line references (--no-location: a
#                change of the code does not touch every entry); msgfmt -c check
#                of every po file; the xml step only when there are xml files;
#                the po files are still merged when only the POT-Creation-Date
#                changed (a po file out of step with the pot is updated too)
#          2.2 - as updateallpo.sh 1.4 of E2iPlayer: a failed xgettext / msguniq
#                (or a pot without strings) restores the previous pot and stops
#                before the po files are touched; shell hygiene (quoting, "--",
#                language list from a glob instead of ls, find options as array)
#          2.3 - xgettext reads its file list (one run, its exit status counts);
#                no python with xml files present stops instead of dropping the
#                xml strings; the domain is read from .py files only; a failed
#                msgmerge counts as failure; msginit is no longer required; a
#                failed first run leaves no partial pot
#          2.4 - xgettext older than 0.23 does not see _() inside f-strings
#                (f"{_('Gender')}: ..."): the strings would vanish from the pot and
#                msgmerge would drop their translations; with such f-strings in the
#                code the script stops on an old xgettext (Ubuntu 24.04 has 0.21)
#
localgsed="sed"
findoptions=()

#
# On Mac OSX find option are specific
#
if [[ "$OSTYPE" == "darwin"* ]]; then
	# Mac OSX
	printf "Script running on Mac OSX [%s]\n" "$OSTYPE"
	findoptions=(-s -X)
	localgsed="gsed"
fi

# fail early with a clear message instead of a cryptic "command not found"
for tool in "$localgsed" xgettext msguniq msgmerge msgattrib msgfmt; do
	if ! command -v "$tool" > /dev/null 2>&1; then
		printf "Error: '%s' not found in PATH - install it first.\n" "$tool" >&2
		exit 1
	fi
done
# xgettext reads _() inside f-strings from 0.23 on; an older one silently loses those strings
xgettext_version=$(xgettext --version | head -n 1 | "$localgsed" -E 's/.* ([0-9]+(\.[0-9]+)+).*/\1/')
if [[ "$(printf '%s\n' 0.23 "$xgettext_version" | sort -V | head -n 1)" != "0.23" ]]; then
	fstrings=$(grep -rIlE --include="*.py" "\bf(\"|')[^\"']*\{[^}]*\b_\(" .. | head -n 5)
	if [[ -n "$fstrings" ]]; then
		printf "Error: xgettext %s does not read _() inside f-strings (needs 0.23 or newer), used in:\n%s\n" "$xgettext_version" "$fstrings" >&2
		exit 1
	fi
	printf "Note: xgettext %s is older than 0.23 (no f-strings with _() found, so it is fine here).\n" "$xgettext_version"
fi
python=$(command -v python3 || command -v python)
if [[ -z "$python" && -n "$(find "${findoptions[@]}" .. -name "*.xml")" ]]; then
	printf "Error: python not found in PATH - needed for the strings of the xml files.\n" >&2
	exit 1
fi

#
# The arguments of xgettext / msgmerge are those of this script (no Makefile).
#
# Extract the plugin language domain from __init__.py or plugin.py
PLUGIN_DOMAIN=$(grep -rI --include="*.py" "PluginLanguageDomain\s*=" .. | head -1 | "$localgsed" "s/.*PluginLanguageDomain\s*=\s*['\"]\\([^'\"]*\\)['\"].*/\\1/")

if [[ -z "$PLUGIN_DOMAIN" ]]; then
	printf "Error: Could not find PluginLanguageDomain in __init__.py or plugin.py\n" >&2
	exit 1
fi

printf "Using plugin domain: %s\n" "$PLUGIN_DOMAIN"

# keep the current pot around so we can tell a real string change from a
# pure POT-Creation-Date bump once the new one is built
if [[ -f "${PLUGIN_DOMAIN}.pot" ]]; then
	cp -- "${PLUGIN_DOMAIN}.pot" "${PLUGIN_DOMAIN}.pot.bak"
fi

printf "Getting list of languages\n"
languages=()
for po in ./*.po; do
	[[ -f "$po" ]] || continue
	po=${po#./}
	languages+=("${po%.po}")
done

printf "Creating temporary file %s-py.pot\n" "$PLUGIN_DOMAIN"
rm -f -- "${PLUGIN_DOMAIN}-py.pot" "${PLUGIN_DOMAIN}-xml.pot"
# one xgettext run over a file list: "find -exec ... +" may split a long list into
# several runs, each overwriting the output, and hides the exit status
find "${findoptions[@]}" .. -name "*.py" > "${PLUGIN_DOMAIN}-py.files"
potok=""
if xgettext --no-wrap -L Python --from-code=UTF-8 -kpgettext:1c,2 -kngettext:1,2 --add-comments="TRANSLATORS:" -d "$PLUGIN_DOMAIN" --package-name="$PLUGIN_DOMAIN" -s -f "${PLUGIN_DOMAIN}-py.files" -o "${PLUGIN_DOMAIN}-py.pot" && [[ -s "${PLUGIN_DOMAIN}-py.pot" ]]; then
	"$localgsed" --in-place "${PLUGIN_DOMAIN}-py.pot" --expression=s/CHARSET/UTF-8/
	potok=1
fi

if [[ -n "$potok" && -n "$(find "${findoptions[@]}" .. -name "*.xml")" ]]; then
	printf "Creating temporary file %s-xml.pot\n" "$PLUGIN_DOMAIN"
	find "${findoptions[@]}" .. -name "*.xml" -exec "$python" xml2po.py {} \+ > "${PLUGIN_DOMAIN}-xml.pot" || potok=""
else
	: > "${PLUGIN_DOMAIN}-xml.pot"
fi
if [[ -n "$potok" ]]; then
	printf "Merging pot files to create: %s.pot\n" "$PLUGIN_DOMAIN"
	cat -- "${PLUGIN_DOMAIN}-py.pot" "${PLUGIN_DOMAIN}-xml.pot" | msguniq -s --no-wrap --no-location -o "${PLUGIN_DOMAIN}.pot" - || potok=""
fi
printf "remove temp pot files\n"
rm -f -- "${PLUGIN_DOMAIN}-py.pot" "${PLUGIN_DOMAIN}-xml.pot" "${PLUGIN_DOMAIN}-py.files"

# a failed xgettext / xml2po / msguniq leaves the old pot or one without
# strings: stop before the po files are merged with it (an empty pot drops
# every translation)
if [[ -z "$potok" ]] || ! grep -q '^msgid "..*"' "${PLUGIN_DOMAIN}.pot" 2> /dev/null; then
	printf "Error: no new %s.pot (xgettext, xml2po or msguniq failed) - the po files are not touched.\n" "$PLUGIN_DOMAIN" >&2
	if [[ -f "${PLUGIN_DOMAIN}.pot.bak" ]]; then
		mv -- "${PLUGIN_DOMAIN}.pot.bak" "${PLUGIN_DOMAIN}.pot"
	else
		rm -f -- "${PLUGIN_DOMAIN}.pot"  # First run: no partial pot.
	fi
	exit 1
fi

# if nothing but the auto-generated POT-Creation-Date line differs from the
# previous pot, keep the previous one (no empty git diff); the languages are
# still processed: a po file out of step with the pot is merged
if [[ -f "${PLUGIN_DOMAIN}.pot.bak" ]]; then
	grep -v "^\"POT-Creation-Date:" "${PLUGIN_DOMAIN}.pot" > "${PLUGIN_DOMAIN}.pot.tmp1"
	grep -v "^\"POT-Creation-Date:" "${PLUGIN_DOMAIN}.pot.bak" > "${PLUGIN_DOMAIN}.pot.tmp2"
	if diff -q "${PLUGIN_DOMAIN}.pot.tmp1" "${PLUGIN_DOMAIN}.pot.tmp2" > /dev/null; then
		printf "No string changes (only POT-Creation-Date) - keeping the pot as it is.\n"
		mv -- "${PLUGIN_DOMAIN}.pot.bak" "${PLUGIN_DOMAIN}.pot"
	fi
	rm -f -- "${PLUGIN_DOMAIN}.pot.bak" "${PLUGIN_DOMAIN}.pot.tmp1" "${PLUGIN_DOMAIN}.pot.tmp2"
fi

failed=""
for lang in "${languages[@]}"; do
	po="./${lang}.po"
	printf "Updating existing translation file %s.po\n" "$lang"
	if ! msgmerge --backup=none --no-wrap --no-location --no-fuzzy-matching -s -U "$po" "${PLUGIN_DOMAIN}.pot"; then
		printf "Error: msgmerge failed for %s.po\n" "$lang" >&2
		failed=1
		continue
	fi
	touch -- "$po"
	msgattrib --no-wrap --no-location --no-obsolete "$po" -o "$po"
	# the mo files are part of the repository, the recipes do not compile them
	mkdir -p -- "${lang}/LC_MESSAGES"
	if ! msgfmt -c -o "${lang}/LC_MESSAGES/${PLUGIN_DOMAIN}.mo" "$po"; then
		printf "Error: msgfmt -c failed for %s.po\n" "$lang" >&2
		failed=1
	fi
done
# a new language: msginit -l <lang> -o <lang>.po -i <domain>.pot --no-translator, then run this script again

if [[ -n "$failed" ]]; then
	exit 1
fi
printf "pot update from script finished!\n"
