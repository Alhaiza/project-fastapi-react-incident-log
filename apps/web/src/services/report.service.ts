import type { Report } from '@/types/report'

const MOCK_REPORTS: Report[] = [
  { id: '1', title: 'Laporan Kinerja Q1 2026', status: 'published', authorId: 'user-1', createdAt: '2026-03-31' },
  { id: '2', title: 'Analisis Pasar Regional', status: 'approved', authorId: 'user-2', createdAt: '2026-04-10' },
  { id: '3', title: 'Evaluasi Program Pelatihan', status: 'review', authorId: 'user-1', createdAt: '2026-05-01' },
  { id: '4', title: 'Audit Internal Divisi IT', status: 'review', authorId: 'user-3', createdAt: '2026-05-15' },
  { id: '5', title: 'Rencana Anggaran 2027', status: 'draft', authorId: 'user-2', createdAt: '2026-06-01' },
  { id: '6', title: 'Laporan Kepuasan Pelanggan', status: 'draft', authorId: 'user-4', createdAt: '2026-06-05' },
  { id: '7', title: 'Review Vendor Teknologi', status: 'rejected', authorId: 'user-3', createdAt: '2026-04-20' },
  { id: '8', title: 'Studi Kelayakan Ekspansi', status: 'approved', authorId: 'user-1', createdAt: '2026-05-28' },
]

export const reportService = {
  list: (params?: { status?: string; search?: string }): Promise<Report[]> => {
    let result = [...MOCK_REPORTS]
    if (params?.status) result = result.filter((r) => r.status === params.status)
    if (params?.search) result = result.filter((r) => r.title.toLowerCase().includes(params.search!.toLowerCase()))
    return Promise.resolve(result)
  },

  getById: (id: string): Promise<Report | undefined> =>
    Promise.resolve(MOCK_REPORTS.find((r) => r.id === id)),
}
