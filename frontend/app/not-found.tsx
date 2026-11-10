import Link from "next/link";
export default function NotFound() {
  return (
    <div className="panel empty-state">
      <p className="eyebrow">WORKSPACE / 404</p>
      <h1>This page could not be found.</h1>
      <p>Choose a workspace view or check the record ID.</p>
      <Link className="action" href="/">
        Return to overview
      </Link>
    </div>
  );
}
