/*
 * Copyright (c) 2021-2026 ahriman team.
 *
 * This file is part of ahriman
 * (see https://github.com/arcan1s/ahriman).
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program. If not, see <http://www.gnu.org/licenses/>.
 */
import ListIcon from "@mui/icons-material/List";
import { Box, Button, Menu, MenuItem, Typography } from "@mui/material";
import { skipToken, useQuery } from "@tanstack/react-query";
import CodeBlock from "components/common/CodeBlock";
import { QueryKeys } from "hooks/QueryKeys";
import { useAutoScroll } from "hooks/useAutoScroll";
import { useBuildLogStream } from "hooks/useBuildLogStream";
import { useClient } from "hooks/useClient";
import { navigate, packageHref, useLocationQuery } from "hooks/useLocationQuery";
import type { LogRecord } from "models/LogRecord";
import type { RepositoryId } from "models/RepositoryId";
import type React from "react";
import { useEffect, useMemo, useState } from "react";

interface Logs {
    created: number;
    logs: string;
    processId: string;
    version: string;
}

interface BuildLogsTabProps {
    packageBase: string;
    repository: RepositoryId;
}

function convertLogs(records: LogRecord[], filter?: (record: LogRecord) => boolean): string {
    const filtered = filter ? records.filter(filter) : records;
    return filtered
        .map(record => `[${new Date(record.created * 1000).toISOString()}] ${record.message}`)
        .join("\n");
}

export default function BuildLogsTab({
    packageBase,
    repository,
}: BuildLogsTabProps): React.JSX.Element {
    const client = useClient();
    useBuildLogStream(packageBase, repository);
    const query = new URLSearchParams(useLocationQuery());
    const selectedProcessId = query.get("process_id");
    const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);

    const { data: allLogs } = useQuery<LogRecord[]>({
        enabled: !!packageBase,
        queryFn: () => client.fetch.fetchPackageLogs(packageBase, repository),
        queryKey: QueryKeys.logs(packageBase, repository),
        refetchOnMount: "always",
    });

    // Build version selectors from all logs
    const versions = useMemo<Logs[]>(() => {
        if (!allLogs || allLogs.length === 0) {
            return [];
        }

        const grouped = new Map<string, LogRecord & { minCreated: number }>();
        for (const record of allLogs) {
            const key = record.process_id;
            const existing = grouped.get(key);
            if (!existing) {
                grouped.set(key, { ...record, minCreated: record.created });
            } else {
                existing.minCreated = Math.min(existing.minCreated, record.created);
            }
        }

        return Array.from(grouped.values())
            .sort((left, right) => right.minCreated - left.minCreated)
            .map(record => ({
                created: record.minCreated,
                logs: convertLogs(
                    allLogs,
                    right => record.process_id === right.process_id,
                ),
                processId: record.process_id,
                version: record.version,
            }));
    }, [allLogs]);

    const activeVersion = versions.find(run => run.processId === selectedProcessId);
    const newestProcessId = versions[0]?.processId;

    useEffect(() => {
        if (selectedProcessId === null && newestProcessId) {
            navigate(packageHref({ process_id: newestProcessId }));
        }
    }, [selectedProcessId, newestProcessId]);

    // Refresh active version logs
    const { data: versionLogs } = useQuery<LogRecord[]>({
        queryFn: activeVersion
            ? () => client.fetch.fetchPackageLogs(
                packageBase, repository, activeVersion.processId,
            )
            : skipToken,
        queryKey: QueryKeys.logsRun(packageBase, repository, activeVersion?.processId ?? ""),
        refetchOnMount: "always",
    });

    // Derive displayed logs: prefer fresh polled data when available
    const displayedLogs = useMemo(() => {
        if (versionLogs && versionLogs.length > 0) {
            return convertLogs(versionLogs);
        }
        return activeVersion?.logs ?? "";
    }, [versionLogs, activeVersion]);

    const { preRef, handleScroll, scrollToBottom, resetScroll } = useAutoScroll();

    // Reset scroll tracking when active version changes
    useEffect(() => {
        resetScroll();
    }, [selectedProcessId, resetScroll]);

    // Scroll to bottom on new logs
    useEffect(() => {
        scrollToBottom();
    }, [displayedLogs, scrollToBottom]);

    return <Box sx={{ display: "flex", gap: 1, mt: 1 }}>
        <Box>
            <Button
                aria-label="Select version"
                onClick={event => setAnchorEl(event.currentTarget)}
                size="small"
                startIcon={<ListIcon />}
            />
            <Menu
                anchorEl={anchorEl}
                onClose={() => setAnchorEl(null)}
                open={Boolean(anchorEl)}
            >
                {versions.map(logs =>
                    <MenuItem
                        key={logs.processId}
                        onClick={() => {
                            navigate(packageHref({ process_id: logs.processId }));
                            setAnchorEl(null);
                        }}
                        selected={logs === activeVersion}
                    >
                        <Typography variant="body2">
                            {logs.version} · {new Date(logs.created * 1000).toISOStringShort()}
                        </Typography>
                    </MenuItem>,
                )}
                {versions.length === 0 &&
                    <MenuItem disabled>No logs available</MenuItem>
                }
            </Menu>
        </Box>

        <Box sx={{ flex: 1 }}>
            <CodeBlock
                content={displayedLogs}
                downloadFilename={activeVersion
                    ? `${packageBase}-${activeVersion.version}-${activeVersion.processId}.log`
                    : undefined}
                height={400}
                onScroll={handleScroll}
                preRef={preRef}
            />
        </Box>
    </Box>;
}
