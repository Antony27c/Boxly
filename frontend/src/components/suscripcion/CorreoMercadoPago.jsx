import Field from '@/components/ui/Field'

// Mercado Pago solo deja pagar a la cuenta de este correo, que puede no ser el de Boxly.
export default function CorreoMercadoPago({ value, onChange, disabled = false }) {
  return (
    <div className="max-w-md">
      <Field
        label="Correo de tu cuenta de Mercado Pago"
        type="email"
        autoComplete="email"
        ayuda="Tiene que ser el mismo con el que entrás a Mercado Pago."
        value={value}
        disabled={disabled}
        onChange={(evento) => onChange(evento.target.value)}
      />
    </div>
  )
}
