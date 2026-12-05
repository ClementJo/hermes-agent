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

function ArtifactTable<T extends { id: string }>({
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

interface GalleryProps<T extends { id: string }> {
  files: ArtifactTableProps<T>
  fileNavigation?: ReactNode
  images?: readonly T[]
  imageNavigation?: ReactNode
  renderImage?: (record: T) => ReactNode
}

export function ArtifactGallery<T extends { id: string }>({
  files, fileNavigation, images, imageNavigation, renderImage
}: GalleryProps<T>) {
  const toolbar = 'sticky top-0 z-10 -mx-3 flex h-7 items-center gap-3 overflow-x-auto bg-background px-3'

  return (
    <div className="h-full overflow-y-auto [scrollbar-gutter:stable]">
      <div className="flex flex-col gap-3 px-3 pb-2">
        {images && images.length > 0 && renderImage && (
          <section className="flex flex-col">
            {imageNavigation && <div className={toolbar}>{imageNavigation}</div>}
            <div className="grid grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] items-start gap-2 pt-1.5">
              {images.map(renderImage)}
            </div>
          </section>
        )}
        {files.artifacts.length > 0 && (
          <section className="flex flex-col">
            {fileNavigation && <div className={toolbar}>{fileNavigation}</div>}
            <div className="overflow-x-auto rounded-lg border border-(--ui-stroke-tertiary) bg-(--ui-chat-bubble-background)">
              <ArtifactTable {...files} />
            </div>
          </section>
        )}
      </div>
    </div>
  )
}
