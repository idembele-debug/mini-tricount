import { useAppRoute } from './hooks/useAppRoute.ts'
import { useSession } from './hooks/useSession.ts'
import AddExpensePage from './pages/AddExpensePage.tsx'
import AuthPage from './pages/AuthPage.tsx'
import GroupDetailPage from './pages/GroupDetailPage.tsx'
import GroupsPage from './pages/GroupsPage.tsx'
import ProfilePage from './pages/ProfilePage.tsx'
import ChatPage from './pages/ChatPage.tsx'

export default function App() {
  const session = useSession()
  const navigation = useAppRoute()
  const { route } = navigation

  if (!session.user) {
    return (
      <AuthPage
        pending={session.pending}
        error={session.error}
        onLogin={session.login}
        onRegister={session.register}
        onClearError={session.clearError}
      />
    )
  }

  const user = session.user
  const groupsActive = route.name === 'groups' || route.name === 'group' || route.name === 'expense'
  const currentGroupId = 'groupId' in route ? route.groupId : null

  function logout() {
    session.logout()
    navigation.reset()
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <button type="button" className="brand" onClick={navigation.openGroups}>
          Mini-Tricount
        </button>
        <nav className="topnav" aria-label="Navigation principale">
          <button
            type="button"
            aria-current={groupsActive ? 'page' : undefined}
            onClick={navigation.openGroups}
          >
            Groupes
          </button>
          <button
            type="button"
            aria-current={route.name === 'profile' ? 'page' : undefined}
            onClick={navigation.openProfile}
          >
            Profil
          </button>
          {currentGroupId !== null && (
            <button
              type="button"
              aria-current={route.name === 'chat' ? 'page' : undefined}
              onClick={() => navigation.openChat(currentGroupId)}
            >
              Chat
            </button>
          )}
        </nav>
      </header>
      <main className="app-main">
        {route.name === 'groups' && <GroupsPage onOpen={navigation.openGroup} />}
        {route.name === 'group' && (
          <GroupDetailPage
            groupId={route.groupId}
            currentUserId={user.id}
            onBack={navigation.openGroups}
            onAddExpense={() => navigation.openExpense(route.groupId)}
            onOpenChat={() => navigation.openChat(route.groupId)}
            onMembershipChanged={navigation.openGroups}
          />
        )}
        {route.name === 'chat' && (
          <ChatPage groupId={route.groupId} onBack={() => navigation.openGroup(route.groupId)} />
        )}
        {route.name === 'expense' && (
          <AddExpensePage
            groupId={route.groupId}
            currentUserId={user.id}
            onCancel={() => navigation.openGroup(route.groupId)}
            onCreated={() => navigation.openGroup(route.groupId)}
          />
        )}
        {route.name === 'profile' && <ProfilePage user={user} onLogout={logout} />}
      </main>
    </div>
  )
}
