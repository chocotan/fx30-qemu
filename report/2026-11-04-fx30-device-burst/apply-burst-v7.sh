#!/bin/sh
# FX30 6.01 only. Host backup and QEMU v7 verification must precede use.
set -eu
PATH=/sbin:/bin:/usr/sbin:/usr/bin
export PATH
APP=/usr/lib/appFw.so
USR=/usr
VERSION=/version.txt
STATUS=/proc/$$/status
MODE=/sys/power/image_mode
BACKEND=/sys/power/image_dev
HEADER=/dev/cnflasha5
MOUNTS=/proc/mounts
WORK=/tmp/jiritsu/fx30-burst-v7.$$
OLD=72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
NEW=ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886
HELPER=/tmp/jiritsu/fx30-burst-pwrite
HELPER_SHA=eab2baf539c0ba0bf535930c5f5cc3f7033d72e285b6fcfeef8caa24f43a4fdf
DIRTY=0
CREATED=0
fail() { echo "ERROR=$1"; exit "${2:-1}"; }
hash() {
    HASH_LINE=$(/usr/bin/openssl dgst -sha256 "$1") || return 1
    echo "${HASH_LINE##* }"
}
check_mount() {
    MOUNT_MODE=$1
    RECORD=$(busybox grep "^/dev/nflasha15 $USR ext2 " "$MOUNTS") || return 1
    echo "USR_MOUNT=$RECORD"
    set -- $RECORD
    [ "$#" -eq 6 ] || return 1
    case ",$4," in *,"$MOUNT_MODE",*) return 0;; *) return 1;; esac
}
restore_ro() {
    mount -o remount,ro "$USR"
    RO_MOUNT_RC=$?
    echo "USR_REMOUNT_RO_RC=$RO_MOUNT_RC"
    check_mount ro
    RO_CHECK_RC=$?
    echo "USR_RO_VERIFY_RC=$RO_CHECK_RC"
    [ "$RO_MOUNT_RC" -eq 0 ] && [ "$RO_CHECK_RC" -eq 0 ]
}
rollback() {
    ROLLBACK_RC=0
    echo ROLLBACK_BEGIN
    if mount -o remount,rw "$USR" && check_mount rw; then
        "$HELPER" --rollback
        HELPER_ROLLBACK_RC=$?
        echo "HELPER_ROLLBACK_RC=$HELPER_ROLLBACK_RC"
        [ "$HELPER_ROLLBACK_RC" -eq 0 ] || ROLLBACK_RC=1
    else
        echo ROLLBACK_REMOUNT_RW_FAILED=1
        ROLLBACK_RC=1
    fi
    sync || ROLLBACK_RC=1
    RESTORED=$(hash "$APP") || ROLLBACK_RC=1
    echo "APPFW_SHA_ROLLBACK=$RESTORED"
    [ "$RESTORED" = "$OLD" ] || ROLLBACK_RC=1
    echo "ROLLBACK_RC=$ROLLBACK_RC"
    return "$ROLLBACK_RC"
}
finish() {
    RESULT=$?
    trap - 0
    trap '' HUP INT TERM
    set +e
    echo "PATCH_ORIGINAL_RC=$RESULT"
    if [ "$RESULT" -eq 0 ]; then
        restore_ro || RESULT=92
    fi
    if [ "$RESULT" -ne 0 ]; then
        if [ "$DIRTY" -eq 1 ]; then
            rollback
        fi
        restore_ro || echo USR_RO_RESTORE_FAILED=1
    fi
    if [ "$CREATED" -eq 1 ]; then
        if ! rm -f "$WORK/header" || ! rmdir "$WORK"; then
            echo TEMP_CLEANUP_FAILED=1
            [ "$RESULT" -ne 0 ] || RESULT=94
        fi
    fi
    if ! rm -f "$HELPER"; then
        echo HELPER_CLEANUP_FAILED=1
        [ "$RESULT" -ne 0 ] || RESULT=96
    fi
    if ! rm -f "$0"; then
        echo SCRIPT_CLEANUP_FAILED=1
        [ "$RESULT" -ne 0 ] || RESULT=95
    fi
    [ "$RESULT" -ne 0 ] || echo PATCH_VERIFIED=1
    echo "PATCH_FINAL_RC=$RESULT"
    exit "$RESULT"
}
trap finish 0
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
[ "$(cat "$VERSION")" = '31182_15.2025122501' ] || fail FIRMWARE 11
set -- $(busybox grep '^Uid:' "$STATUS")
[ "$#" -eq 5 ] && [ "$2:$3:$4:$5" = '0:0:0:0' ] || fail UID 12
set -- $(busybox grep '^Gid:' "$STATUS")
[ "$#" -eq 5 ] && [ "$2:$3:$4:$5" = '0:0:0:0' ] || fail GID 13
[ -f "$APP" ] && [ ! -L "$APP" ] || fail APP_FILE 14
DETAIL=$(ls -ln "$APP")
set -- $DETAIL
[ "${5:-}" = '79032104' ] || fail APP_SIZE 15
BEFORE=$(hash "$APP")
echo "APPFW_SHA_BEFORE=$BEFORE"
[ "$BEFORE" = "$OLD" ] || fail APP_SHA 16
[ "$(cat "$MODE")" = '0' ] || fail WBI_MODE 17
[ "$(cat "$BACKEND")" = '*wbi4' ] || fail WBI_BACKEND 18
check_mount ro || fail USR_INITIAL_MOUNT 19
[ -f "$HELPER" ] && [ ! -L "$HELPER" ] || fail HELPER_FILE 20
ACTUAL_HELPER_SHA=$(hash "$HELPER")
echo "PWRITE_SHA_BEFORE=$ACTUAL_HELPER_SHA"
[ "$ACTUAL_HELPER_SHA" = "$HELPER_SHA" ] || fail HELPER_SHA 20
chmod 700 "$HELPER"
umask 077
mkdir "$WORK"
CREATED=1
dd if="$HEADER" of="$WORK/header" bs=512 count=1
WBI_SHA=$(hash "$WORK/header")
echo "WBI_HEADER_SHA=$WBI_SHA"
[ "$WBI_SHA" = '076a27c79e5ace2a3d47f9dd2e83e4ff6ea8872b3c2218f66c92b89b55f36560' ] || fail WBI_HEADER 21
mount -o remount,rw "$USR"
check_mount rw || fail USR_RW_VERIFY 24
DIRTY=1
"$HELPER"
sync
AFTER=$(hash "$APP")
echo "APPFW_SHA_AFTER=$AFTER"
[ "$AFTER" = "$NEW" ] || fail APP_POST_SHA 25
