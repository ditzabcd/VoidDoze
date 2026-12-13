#!/system/bin/sh
# Installer-only XML transformation. No writes to real system partitions.
patch_gms_xml() {
  awk '
    { doc=doc $0 "\n" }
    END {
      out=""; n=length(doc); i=1
      while (i<=n) {
        if (substr(doc,i,4)=="<!--") {
          end=index(substr(doc,i+4),"-->")
          if (!end) exit 1
          size=end+6; out=out substr(doc,i,size); i+=size; continue
        }
        if (substr(doc,i,9)=="<![CDATA[") {
          end=index(substr(doc,i+9),"]]>")
          if (!end) exit 1
          size=end+11; out=out substr(doc,i,size); i+=size; continue
        }
        if (substr(doc,i,1)!="<") { out=out substr(doc,i,1); i++; continue }
        quote=""; j=i+1
        for (;j<=n;j++) {
          ch=substr(doc,j,1)
          if (quote!="") { if (ch==quote) quote="" }
          else if (ch=="\"" || ch==sprintf("%c",39)) quote=ch
          else if (ch==">") break
        }
        if (j>n) exit 1
        tag=substr(doc,i,j-i+1); name=tag
        sub(/^</,"",name); sub(/[[:space:]\/>].*$/,"",name)
        target=(name=="allow-in-power-save" || name=="allow-in-power-save-except-idle" ||
          name=="allow-in-data-usage-save" || name=="allow-unthrottled-location" ||
          name=="allow-ignore-location-settings")
        # Normalize quotes only in the copy used for attribute matching.
        matchtag=tag; gsub(sprintf("%c",39),"\"",matchtag)
        if (target && matchtag ~ /[[:space:]]package[[:space:]]*=[[:space:]]*"com[.]google[.]android[.]gms"/) {
          if (tag !~ /\/[[:space:]]*>$/) {
            # Accept an explicit empty closing tag, but never remove nested XML.
            tail=substr(doc,j+1); pattern="^[[:space:]]*</" name "[[:space:]]*>"
            if (!match(tail,pattern)) exit 1
            j+=RLENGTH
          }
        } else out=out tag
        i=j+1
      }
      printf "%s",out
    }' "$1" > "$2"
}

prepare_xml_overlay() {
  XML_ROOT=${XML_ROOT:-/}
  XML_COUNT=0
  : > "$MODPATH/xml-files"
  for PART in system product system_ext vendor odm oem; do
    for KIND in sysconfig permissions; do
      DIR="${XML_ROOT%/}/$PART/etc/$KIND"
      [ -d "$DIR" ] || continue
      for XML in "$DIR"/*.xml; do
        [ -f "$XML" ] || continue
        case "$PART" in
          system) REL="system/etc/$KIND/${XML##*/}" ;;
          *) REL="system/$PART/etc/$KIND/${XML##*/}" ;;
        esac
        SOURCE="$XML"
        # Upgrades may see our mounted copy. Reuse its saved source only when
        # the visible file is byte-identical to the previous generated overlay.
        if [ -f "$OLD/$REL" ] && [ -f "$OLD/xml-original/$REL" ] &&
           cmp -s "$XML" "$OLD/$REL"; then
          SOURCE="$OLD/xml-original/$REL"
        fi
        PATCHED="$MODPATH/xml-patch.tmp"
        patch_gms_xml "$SOURCE" "$PATCHED" || return 1
        if cmp -s "$SOURCE" "$PATCHED"; then
          rm -f "$PATCHED"
          continue
        fi
        mkdir -p "$MODPATH/${REL%/*}" "$MODPATH/xml-original/${REL%/*}" || return 1
        cp -p "$SOURCE" "$MODPATH/xml-original/$REL" || return 1
        mv -f "$PATCHED" "$MODPATH/$REL" || return 1
        printf '%s\n' "$REL" >> "$MODPATH/xml-files" || return 1
        XML_COUNT=$((XML_COUNT + 1))
      done
    done
  done
  ui_print "- GMS XML overlays prepared: $XML_COUNT file(s). Reboot required."
}
