import { Box, Button, List, ListItem, ListItemText, Typography } from "@mui/material";

import { useConfirmUser, usePending } from "../api/hooks";
import { getErrorMessage } from "./error";

export default function ModeratorPage() {
  const pending = usePending(true);
  const confirmUser = useConfirmUser();

  return (
    <>
      <Typography variant="h5" gutterBottom>
        Подтверждение учетных записей студентов
      </Typography>
      {pending.isError && <Typography color="error">{getErrorMessage(pending.error)}</Typography>}
      <List>
        {(pending.data ?? []).map((user) => (
          <ListItem
            key={user.id}
            sx={{ borderBottom: "1px solid rgba(0,0,0,0.08)" }}
            secondaryAction={
              <Button
                variant="contained"
                size="small"
                onClick={() => confirmUser.mutate(user.id)}
                data-testid={`confirm-${user.login}`}
              >
                Подтвердить
              </Button>
            }
          >
            <ListItemText primary={`${user.fio} (${user.login})`} secondary={user.group ?? "—"} />
          </ListItem>
        ))}
      </List>
      {(pending.data ?? []).length === 0 && !pending.isError && (
        <Typography color="text.secondary">
          <Box component="span">Нет записей, ожидающих подтверждения</Box>
        </Typography>
      )}
    </>
  );
}
