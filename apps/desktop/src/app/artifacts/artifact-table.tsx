import type { ReactNode } from 'react'

export interface ArtifactTableColumn<T> {
  id: string
  title: ReactNode
  headingClassName?: string
  cellClassName?: string
  render: (artifact: T) => ReactNode
}

interface ArtifactTableProps<T> {
  artifacts: readonly T[]
  columns: readonly ArtifactTableColumn<T>[]
  className?: string
  headingClassName?: string
}

export function ArtifactTable<T extends { id: string }>({
  artifacts, columns, className, headingClassName
}: ArtifactTableProps<T>) {
  return (
    <table className={className}>
      <thead className={headingClassName}>
        <tr>
          {columns.map(column => (
            <th className={column.headingClassName} key={column.id} scope="col">
              {column.title}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {artifacts.map(artifact => (
          <tr className="group/artifact" key={artifact.id}>
            {columns.map(column => (
              <td className={column.cellClassName} key={column.id}>{column.render(artifact)}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
