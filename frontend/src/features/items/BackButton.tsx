import { Link, useNavigate } from "react-router";
import { useHasPrevious } from "../../app/back.ts";
import { Button } from "../../components/controls.tsx";

/** Back in the history, so that a list keeps its page, filters and position. An address opened directly has none. */
export function BackButton({ to, label }: { to: string; label: string }) {
  const navigate = useNavigate();
  const previous = useHasPrevious();
  if (!previous)
    return (
      <Link className="button" to={to}>
        {label}
      </Link>
    );
  return <Button onClick={() => void navigate(-1)}>{label}</Button>;
}
