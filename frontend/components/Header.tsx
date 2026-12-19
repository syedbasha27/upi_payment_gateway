import Link from "next/link";

export default function Header() {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <Link href="/" className="brand">
          <span className="brand-mark" aria-hidden="true">
            {"\u20b9"}
          </span>
          <span className="brand-name">EasyPay</span>
        </Link>
        <nav className="nav">
          <Link href="/demo/">Demo</Link>
          <Link href="/dashboard/">Dashboard</Link>
        </nav>
      </div>
    </header>
  );
}
