import { Card, CardContent, Chip, List, ListItemButton, Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";

import { useLabs } from "../api/hooks";
import { MSG } from "../messages";
import { getErrorMessage } from "./error";
import type { LabListItem } from "../types";

function summaryChip(item: LabListItem): React.ReactNode | null {
  switch (item.report_status) {
    case "graded":
      return (
        <Chip color="success" size="small" label={`${MSG.GRADE_LABEL}: ${item.grade ?? "—"}`} />
      );
    case "returned":
      return (
        <Chip
          color="warning"
          size="small"
          label={`${MSG.RETURNED_LABEL} ${item.returned_at ? item.returned_at.replace("T", " ").slice(0, 16) : ""}`}
        />
      );
    case "submitted":
      return <Chip color="info" size="small" label={MSG.ON_CHECK_LABEL} />;
    case "draft":
      return <Chip size="small" label="черновик" />;
    default:
      return null;
  }
}

export default function StudentLabsPage() {
  const labs = useLabs(true);
  const navigate = useNavigate();

  if (labs.isError) return <Typography color="error">{getErrorMessage(labs.error)}</Typography>;

  return (
    <>
      <Typography variant="h5" gutterBottom>
        Лабораторные работы
      </Typography>
      <Card>
        <CardContent>
          <List disablePadding>
            {(labs.data ?? []).map((item) => (
              <ListItemButton
                key={item.id}
                disabled={!item.is_active}
                onClick={() => navigate(`/labs/${item.id}`)}
                sx={{ borderBottom: "1px solid rgba(0,0,0,0.08)" }}
              >
                <Typography sx={{ flexGrow: 1 }}>{item.title}</Typography>
                {!item.is_active ? (
                  <Typography color="text.secondary">{MSG.LAB_IN_PROGRESS}</Typography>
                ) : (
                  summaryChip(item)
                )}
              </ListItemButton>
            ))}
          </List>
        </CardContent>
      </Card>
    </>
  );
}
