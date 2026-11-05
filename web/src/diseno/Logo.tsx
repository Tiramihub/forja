interface Props {
  tamano?: number;
  conNombre?: boolean;
}

/** Logotipo propio de Forja: tres capas apiladas, como un lingote. */
export function Logo({ tamano = 28, conNombre = true }: Props) {
  return (
    <span className="logo" role="img" aria-label="Forja">
      <svg width={tamano} height={tamano} viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="8" fill="var(--panel-2)" />
        <path d="M7 21h18l-2 4H9zM9 13h14l3 5H6zM12 6h8l2 5H10z" fill="var(--acento)" />
      </svg>
      {conNombre && <span className="logo-nombre">Forja</span>}
    </span>
  );
}
