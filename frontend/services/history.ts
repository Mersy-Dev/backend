import { getHistory, getSession } from "@/services/api";
import type { SessionOut } from "@/types/verification";

export interface SessionListItem extends SessionOut {
  displayTitle: string;
}

export interface HistoryOverview {
  totalCount: number;
  items: SessionListItem[];
}

export async function getHistoryOverview(limit?: number): Promise<HistoryOverview> {
  const sessions = (await getHistory()).slice().sort(
    (left, right) =>
      new Date(right.created_at).getTime() - new Date(left.created_at).getTime(),
  );
  const selectedSessions =
    limit === undefined ? sessions : sessions.slice(0, limit);

  const items = await Promise.all(
    selectedSessions.map(async (session) => {
      const title = session.title?.trim();
      if (title) {
        return { ...session, displayTitle: title };
      }

      const detail = await getSession(session.id);
      const preview = detail.original_text.trim().slice(0, 60);
      return {
        ...session,
        displayTitle: preview || "Untitled verification",
      };
    }),
  );

  return { totalCount: sessions.length, items };
}
