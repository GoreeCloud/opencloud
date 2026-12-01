# Linux read-only network drive pilot

Use an existing reviewed rclone installation with a server-restricted read-only app token and exact HTTPS WebDAV directory URL ending in /GoreeCloud/. Do not grant access to a wider space to make mounting work. A client-side path and --read-only are defense in depth, not authorization boundaries. Verify the server token's actual permissions independently before mounting.

Use a new, dedicated local mount directory. Run rclone config interactively, choose WebDAV, and configure only the approved URL and scoped account. Check whether the installed rclone version and vendor mode support the actual server. Do not pass passwords in command arguments, log them, or publish the configuration; rclone's password obscuring is not encryption. Protect the configuration with filesystem permissions and encrypted storage.

Example for a remote named goreecloud-ro (not a preconfigured remote):

```sh
rclone version
rclone lsf goreecloud-ro: --max-depth 1
mkdir -m 700 "$HOME/GoreeCloud-ReadOnly"
rclone mount goreecloud-ro: "$HOME/GoreeCloud-ReadOnly" --read-only --vfs-cache-mode off
```

Keep the initial mount in the foreground, do not use --allow-other, and do not enable persistent services before verifying permissions and behavior. Filesystem applications can read mounted data, and their own caches may persist it. Review client-side access and caching risks. On Linux, unmount via the installed fusermount3 or fusermount command with -u and the exact mount directory after closing applications. Never delete the mount directory while mounted.

This is a pilot runbook, not a verified live mount. No authenticated server testing or production setup has been completed.
