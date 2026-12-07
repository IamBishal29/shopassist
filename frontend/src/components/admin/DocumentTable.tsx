import type { DocumentInfo } from '@/api/admin'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

interface DocumentTableProps {
  documents: DocumentInfo[] | undefined
  loading: boolean
  error: Error | null
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })
const fullFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeStyle: 'short' })

export function DocumentTable({ documents, loading, error }: DocumentTableProps) {
  if (error) {
    return (
      <p role="alert" className="text-destructive text-sm">
        {error.message}
      </p>
    )
  }
  if (loading || !documents) {
    return (
      <p role="status" className="text-muted-foreground text-sm">
        Loading documents…
      </p>
    )
  }
  if (documents.length === 0) {
    return (
      <p className="text-muted-foreground text-sm">
        No documents yet. Upload your first policy above.
      </p>
    )
  }
  return (
    <Table>
      <TableCaption className="sr-only">Uploaded documents</TableCaption>
      <TableHeader>
        <TableRow>
          <TableHead>Name</TableHead>
          <TableHead className="text-right">Chunks</TableHead>
          <TableHead>Added</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {documents.map((d) => (
          <TableRow key={d.id}>
            <TableCell className="max-w-36 truncate font-medium sm:max-w-80" title={d.name}>
              {d.name}
            </TableCell>
            <TableCell className="text-right tabular-nums">{d.chunk_count}</TableCell>
            <TableCell className="whitespace-normal">
              <time dateTime={d.created_at} title={fullFormat.format(new Date(d.created_at))}>
                {dateFormat.format(new Date(d.created_at))}
              </time>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
