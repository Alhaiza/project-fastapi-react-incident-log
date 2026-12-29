import { lazy, Suspense } from 'react'
import { RouteObject } from 'react-router-dom'
import AppLayout from '@/components/layouts/AppLayout'
import BlankLayout from '@/components/layouts/BlankLayout'
import TopLayout from '@/components/layouts/TopLayout'

const App = lazy(() => import('@/App'))
const IncidentPage = lazy(() => import('@/modules/incident/pages/IncidentPage'))

const mainRoutes: RouteObject[] = [
  {
    path: '/',
    children: [
      {
        element: <BlankLayout />,
        children: [],
      },
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <Suspense><App /></Suspense> },
          {
            path: '/incidents',
            element: (
              <Suspense
                fallback={
                  <div className="dark min-h-screen bg-background-primary p-6 font-sans text-body-md text-font-secondary">
                    Loading Tactical Incident Log...
                  </div>
                }
              >
                <IncidentPage />
              </Suspense>
            ),
          },
          { path: '/path', element: <Suspense><>Component here</></Suspense> },
          
        ],
      },
      {
        element: <TopLayout />,
        children: [
          { path: '/path-2', element: <Suspense><>Component here</></Suspense> },
        ],
      },
    ],
  },
]

export default mainRoutes