import { Alert, AlertDescription } from "@/components/ui/alert";

export function DraftNotice() {
  return (
    <Alert>
      <AlertDescription>
        Черновик. Этот текст не является юридическим документом и не действует, пока его не проверит юрист.
      </AlertDescription>
    </Alert>
  );
}
